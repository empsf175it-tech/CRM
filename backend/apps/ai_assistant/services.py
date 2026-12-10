import json
import time
from datetime import timedelta
from decimal import Decimal

import requests
from django.conf import settings
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from apps.core.permissions import user_has_permission


def get_ai_provider_config(company):
    """Resolve active AI provider from company IntegrationConfiguration or environment variables."""
    from apps.integrations.models import IntegrationConfiguration

    cfg = IntegrationConfiguration.objects.filter(
        company=company, provider="ai_provider", is_active=True
    ).first()
    if cfg:
        provider = (cfg.config_json.get("provider") or "none").strip().lower()
        model = (cfg.config_json.get("model") or "").strip()
        base_url = (cfg.config_json.get("base_url") or "").strip()
        api_key = cfg.get_secret("api_key", "")
        if provider in ("openai", "gemini", "anthropic") and api_key:
            return {"configured": True, "provider": provider, "api_key": api_key, "model": model, "base_url": base_url}
        if provider == "ollama" and base_url:
            return {"configured": True, "provider": "ollama", "api_key": "", "model": model or "llama3.1", "base_url": base_url}

    provider = getattr(settings, "AI_PROVIDER", "none")
    api_key = getattr(settings, "AI_API_KEY", "")
    model = getattr(settings, "AI_MODEL", "")
    base_url = getattr(settings, "AI_API_BASE_URL", "")

    if provider in ("openai", "gemini", "anthropic") and api_key:
        return {"configured": True, "provider": provider, "api_key": api_key, "model": model, "base_url": base_url}
    if provider == "ollama" and base_url:
        return {"configured": True, "provider": "ollama", "api_key": "", "model": model or "llama3.1", "base_url": base_url}

    return {
        "configured": False,
        "provider": "none",
        "api_key": "",
        "model": "",
        "base_url": "",
        "message": (
            "External AI provider is not configured. Set AI_PROVIDER (openai, gemini, anthropic, or ollama) "
            "and AI_API_KEY in backend/.env or configure 'AI Provider' under Settings -> Integrations. "
            "Verified CRM database query results remain available below."
        ),
    }


def call_configured_llm(company, system_prompt: str, user_prompt: str):
    """Call real configured AI provider API. Never fabricates an AI completion if unavailable."""
    cfg = get_ai_provider_config(company)
    if not cfg["configured"]:
        return {
            "ai_configured": False,
            "status": "unconfigured",
            "provider": "none",
            "model": "",
            "text": None,
            "configuration_message": cfg["message"],
            "latency_ms": 0,
        }

    provider = cfg["provider"]
    api_key = cfg["api_key"]
    started = time.monotonic()

    try:
        if provider == "openai":
            model = cfg["model"] or "gpt-4o-mini"
            url = (cfg["base_url"] or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
            resp = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.3,
                },
                timeout=30,
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]

        elif provider == "gemini":
            model = cfg["model"] or "gemini-2.0-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            resp = requests.post(
                url,
                headers={"Content-Type": "application/json"},
                json={
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                },
                timeout=30,
            )
            resp.raise_for_status()
            candidates = resp.json().get("candidates", [])
            text = candidates[0]["content"]["parts"][0]["text"] if candidates else ""

        elif provider == "anthropic":
            model = cfg["model"] or "claude-3-5-haiku-latest"
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": 1024,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
                timeout=30,
            )
            resp.raise_for_status()
            text = resp.json()["content"][0]["text"]

        elif provider == "ollama":
            model = cfg["model"] or "llama3.1"
            url = cfg["base_url"].rstrip("/") + "/api/chat"
            resp = requests.post(
                url,
                json={
                    "model": model,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=45,
            )
            resp.raise_for_status()
            text = resp.json()["message"]["content"]
        else:
            return {
                "ai_configured": False,
                "status": "unconfigured",
                "provider": provider,
                "model": "",
                "text": None,
                "configuration_message": f"Unsupported AI provider '{provider}'.",
                "latency_ms": 0,
            }

        latency_ms = int((time.monotonic() - started) * 1000)
        return {
            "ai_configured": True,
            "status": "success",
            "provider": provider,
            "model": model,
            "text": text,
            "configuration_message": None,
            "latency_ms": latency_ms,
        }
    except Exception as exc:
        latency_ms = int((time.monotonic() - started) * 1000)
        return {
            "ai_configured": True,
            "status": "provider_error",
            "provider": provider,
            "model": cfg.get("model", ""),
            "text": None,
            "configuration_message": f"Configured AI provider ({provider}) returned an error: {exc}",
            "latency_ms": latency_ms,
        }


def query_verified_crm_data(user, prompt: str):
    """
    Retrieve strictly permission-scoped, tenant-isolated VERIFIED database records
    relevant to the user's natural language request.
    """
    company = user.company
    if not company:
        return {"intent": "none", "verified_records": [], "summary": "No company context."}

    q = (prompt or "").lower()
    now = timezone.now()
    branch_filter = {}
    if user.is_branch_restricted and user.branch_id and user.role_slug not in ("super_admin", "company_admin"):
        branch_filter["branch_id"] = user.branch_id

    from apps.customers.models import Customer
    from apps.deals.models import Deal
    from apps.finance.models import Invoice
    from apps.leads.models import Lead
    from apps.support.models import SupportTicket
    from apps.tasks.models import Task

    # 1. Highest-value customers
    if any(k in q for k in ("highest-value", "highest value", "top customer", "best customer", "vip", "ltv")):
        if not user_has_permission(user, "customers", "view"):
            return {"intent": "unauthorized", "summary": "You do not have permission to view customers.", "verified_records": []}
        top = Customer.objects.filter(company=company, **branch_filter).order_by("-lifetime_value")[:10]
        rows = [
            {
                "id": str(c.id),
                "name": c.name,
                "industry": c.industry,
                "lifetime_value": float(c.lifetime_value),
                "health_score": c.health_score,
                "churn_risk": c.churn_risk,
            }
            for c in top
        ]
        return {
            "intent": "top_customers",
            "data_classification": "VERIFIED_DATABASE_DATA",
            "summary": f"Found {len(rows)} highest-value customers ranked by verified Lifetime Value.",
            "verified_records": rows,
        }

    # 2. Leads needing follow-up today
    if any(k in q for k in ("follow-up", "follow up", "leads today", "hot leads", "lead scor")):
        if not user_has_permission(user, "leads", "view"):
            return {"intent": "unauthorized", "summary": "You do not have permission to view leads.", "verified_records": []}
        tomorrow = now + timedelta(days=1)
        leads = (
            Lead.objects.filter(company=company, **branch_filter)
            .exclude(status__in=["converted", "lost", "unqualified"])
            .filter(Q(next_follow_up__lte=tomorrow) | Q(status="new") | Q(score__gte=65))
            .order_by("-score", "next_follow_up")[:12]
        )
        rows = [
            {
                "id": str(l.id),
                "name": l.full_name,
                "company": l.company_name,
                "status": l.status,
                "score": l.score,
                "priority": l.priority,
                "estimated_value": float(l.estimated_value),
                "next_follow_up": l.next_follow_up.isoformat() if l.next_follow_up else None,
            }
            for l in leads
        ]
        return {
            "intent": "leads_followup",
            "data_classification": "VERIFIED_DATABASE_DATA",
            "summary": f"Identified {len(rows)} priority leads requiring follow-up based on verified due dates and lead scores.",
            "verified_records": rows,
        }

    # 3. Deals likely to close this week / sales forecast
    if any(k in q for k in ("close this week", "predict", "forecast", "this month's sales", "sales prediction", "deals")):
        if not user_has_permission(user, "deals", "view"):
            return {"intent": "unauthorized", "summary": "You do not have permission to view deals.", "verified_records": []}
        week_end = (now + timedelta(days=7)).date()
        open_deals = Deal.objects.filter(company=company, status="open", **branch_filter).select_related("customer", "stage")
        closing_soon = open_deals.filter(
            Q(expected_close_date__lte=week_end) | Q(probability__gte=70)
        ).order_by("-probability", "-value")[:10]

        total_open = sum((d.value for d in open_deals), Decimal("0.00"))
        weighted = sum((d.weighted_value for d in open_deals), Decimal("0.00"))
        won_month = (
            Deal.objects.filter(
                company=company,
                status="won",
                actual_close_date__gte=now.replace(day=1).date(),
                **branch_filter,
            ).aggregate(s=Sum("value"))["s"]
            or Decimal("0.00")
        )
        rows = [
            {
                "id": str(d.id),
                "title": d.title,
                "customer": d.customer.name if d.customer else "",
                "stage": d.stage.name if d.stage else "",
                "value": float(d.value),
                "probability": d.probability,
                "weighted_value": float(d.weighted_value),
                "expected_close_date": str(d.expected_close_date or ""),
            }
            for d in closing_soon
        ]
        return {
            "intent": "sales_forecast",
            "data_classification": "VERIFIED_DATA_PLUS_WEIGHTED_PIPELINE_CALCULATION",
            "summary": (
                f"Verified month-to-date won sales: ${won_month:,.2f}. "
                f"Weighted open pipeline estimate (deterministic probability x deal value): ${weighted:,.2f} "
                f"across {open_deals.count()} open deals (${total_open:,.2f} unweighted)."
            ),
            "metrics": {
                "verified_mtd_won_sales": float(won_month),
                "verified_open_pipeline_total": float(total_open),
                "deterministic_weighted_forecast": float(weighted),
                "projected_month_total_estimate": float(won_month + weighted),
            },
            "verified_records": rows,
        }

    # 4. Inactive / Churn risk customers
    if any(k in q for k in ("inactive", "churn", "at risk", "at-risk", "retention")):
        if not user_has_permission(user, "customers", "view"):
            return {"intent": "unauthorized", "summary": "You do not have permission to view customers.", "verified_records": []}
        cutoff = now - timedelta(days=30)
        risky = Customer.objects.filter(company=company, **branch_filter).filter(
            Q(churn_risk__in=["high", "critical"])
            | Q(status__in=["at_risk", "inactive"])
            | Q(last_interaction_at__lt=cutoff)
        ).order_by("health_score")[:12]
        rows = [
            {
                "id": str(c.id),
                "name": c.name,
                "status": c.status,
                "health_score": c.health_score,
                "churn_risk": c.churn_risk,
                "lifetime_value": float(c.lifetime_value),
                "last_interaction_at": c.last_interaction_at.isoformat() if c.last_interaction_at else None,
            }
            for c in risky
        ]
        return {
            "intent": "churn_risk_customers",
            "data_classification": "VERIFIED_DATABASE_DATA",
            "summary": f"Found {len(rows)} inactive or elevated churn-risk customers from live database health metrics.",
            "verified_records": rows,
        }

    # 5. Overdue tasks / recommendations
    if any(k in q for k in ("task", "overdue", "todo", "recommend")):
        if not user_has_permission(user, "tasks", "view"):
            return {"intent": "unauthorized", "summary": "You do not have permission to view tasks.", "verified_records": []}
        tasks = Task.objects.filter(
            company=company, status__in=["todo", "in_progress"], **branch_filter
        ).order_by("due_date")[:12]
        rows = [
            {
                "id": str(t.id),
                "title": t.title,
                "priority": t.priority,
                "status": t.status,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "is_overdue": t.is_overdue,
            }
            for t in tasks
        ]
        return {
            "intent": "task_recommendations",
            "data_classification": "VERIFIED_DATABASE_DATA",
            "summary": f"Retrieved {len(rows)} open tasks prioritized by upcoming and overdue deadlines.",
            "verified_records": rows,
        }

    # 6. Default: Verified Business Snapshot across authorized modules
    snapshot = {}
    if user_has_permission(user, "customers", "view"):
        snapshot["total_customers"] = Customer.objects.filter(company=company, **branch_filter).count()
    if user_has_permission(user, "leads", "view"):
        snapshot["total_leads"] = Lead.objects.filter(company=company, **branch_filter).count()
    if user_has_permission(user, "deals", "view"):
        snapshot["open_deals"] = Deal.objects.filter(company=company, status="open", **branch_filter).count()
        snapshot["won_revenue"] = float(
            Deal.objects.filter(company=company, status="won", **branch_filter).aggregate(s=Sum("value"))["s"] or 0
        )
    if user_has_permission(user, "invoices", "view"):
        snapshot["overdue_invoices"] = Invoice.objects.filter(company=company, status="overdue", **branch_filter).count()
    if user_has_permission(user, "tickets", "view"):
        snapshot["open_tickets"] = SupportTicket.objects.filter(
            company=company, status__in=["new", "open", "in_progress"], **branch_filter
        ).count()

    return {
        "intent": "business_snapshot",
        "data_classification": "VERIFIED_DATABASE_DATA",
        "summary": "Verified live workspace metrics scoped to your authorized company modules.",
        "metrics": snapshot,
        "verified_records": [],
    }
