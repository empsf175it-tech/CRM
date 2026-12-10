import json
from decimal import Decimal
from django.db.models import Avg, Count, Q, Sum
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_assistant.models import AIInteractionLog
from apps.ai_assistant.services import (
    call_configured_llm,
    get_ai_provider_config,
    query_verified_crm_data,
)
from apps.core.audit import record_audit_log
from apps.core.permissions import HasModulePermission, user_has_permission


class AIInteractionLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIInteractionLog
        fields = [
            "id", "feature", "prompt", "provider", "model_name",
            "ai_configured", "response_text", "verified_data_snapshot",
            "latency_ms", "status", "error_message", "created_at",
        ]


class AIStatusView(APIView):
    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "ai"

    def get(self, request):
        cfg = get_ai_provider_config(request.user.company)
        return Response({
            "ai_configured": cfg["configured"],
            "provider": cfg["provider"],
            "model": cfg.get("model", ""),
            "message": cfg.get("message") or f"Connected to {cfg['provider']} ({cfg.get('model') or 'default model'}).",
        })


class AIChatAssistantView(APIView):
    """
    Conversational CRM Assistant.
    - Executes permission-checked live DB queries for verified CRM business data.
    - Invokes the real configured external AI provider for generative reasoning when configured.
    - Explicitly distinguishes verified business data from AI-generated predictions and
      never pretends AI succeeded when no provider is configured.
    """

    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "ai"
    throttle_scope = "ai"

    def post(self, request):
        prompt = (request.data.get("prompt") or "").strip()
        feature = request.data.get("feature", "chat")
        customer_id = request.data.get("customer_id")
        lead_id = request.data.get("lead_id")

        if not prompt:
            return Response({"detail": "Prompt is required."}, status=400)

        company = request.user.company
        verified = query_verified_crm_data(request.user, prompt)

        # Optional specific customer/lead context (strictly tenant + permission checked)
        record_context = {}
        if customer_id and user_has_permission(request.user, "customers", "view"):
            from apps.customers.models import Customer

            cust = Customer.objects.filter(company=company, id=customer_id).first()
            if cust:
                comms = list(cust.communication_logs.values("channel", "subject", "content", "created_at")[:10])
                deals = list(cust.deals.values("title", "status", "value", "probability")[:10])
                tickets = list(cust.tickets.values("ticket_number", "subject", "status", "priority")[:10])
                record_context["customer"] = {
                    "name": cust.name,
                    "industry": cust.industry,
                    "status": cust.status,
                    "health_score": cust.health_score,
                    "churn_risk": cust.churn_risk,
                    "lifetime_value": float(cust.lifetime_value),
                    "recent_communications": comms,
                    "deals": deals,
                    "tickets": tickets,
                }
        if lead_id and user_has_permission(request.user, "leads", "view"):
            from apps.leads.models import Lead

            lead = Lead.objects.filter(company=company, id=lead_id).first()
            if lead:
                record_context["lead"] = {
                    "name": lead.full_name,
                    "company": lead.company_name,
                    "email": lead.email,
                    "source": lead.source,
                    "status": lead.status,
                    "score": lead.score,
                    "estimated_value": float(lead.estimated_value),
                }

        system_prompt = (
            "You are Meridian CRM's Enterprise Intelligence Assistant. "
            "Use ONLY the authorized verified CRM data provided in the context. "
            "Clearly label any forecasts or recommendations as AI-generated predictions distinct from verified CRM records. "
            "Keep responses concise, structured, and executive-ready."
        )
        llm_user_prompt = (
            f"User Request: {prompt}\n\n"
            f"Authorized Verified CRM Data:\n{json.dumps({'verified': verified, 'record_context': record_context}, default=str)}"
        )

        llm_result = call_configured_llm(company, system_prompt, llm_user_prompt)

        log = AIInteractionLog.objects.create(
            company=company,
            branch=request.user.branch,
            created_by=request.user,
            updated_by=request.user,
            user=request.user,
            feature=feature if feature in dict(AIInteractionLog.FEATURE_CHOICES) else "chat",
            prompt=prompt,
            provider=llm_result["provider"],
            model_name=llm_result["model"],
            ai_configured=llm_result["ai_configured"],
            response_text=llm_result["text"] or "",
            verified_data_snapshot=verified,
            latency_ms=llm_result["latency_ms"],
            status=llm_result["status"],
            error_message=llm_result["configuration_message"] or "",
        )

        record_audit_log(
            action="ai_query",
            resource_type="AIAssistant",
            resource_id=log.id,
            resource_name=prompt[:120],
            user=request.user,
            company=company,
            request=request,
        )

        return Response({
            "interaction_id": str(log.id),
            "ai_configured": llm_result["ai_configured"],
            "ai_status": llm_result["status"],
            "ai_provider": llm_result["provider"],
            "ai_model": llm_result["model"],
            "ai_generated_response": llm_result["text"],
            "ai_notice": (
                "AI-generated insights and predictions should be reviewed alongside verified CRM records."
                if llm_result["ai_configured"] and llm_result["status"] == "success"
                else llm_result["configuration_message"]
            ),
            "verified_crm_data": verified,
            "record_context": record_context,
        })


class AIIntelligenceHubView(APIView):
    """
    Provides deterministic CRM intelligence telemetry (clearly tagged as rule-based/verified analytics)
    plus AI provider status for Lead Scoring, Churn Indicators, Sales Forecast, and Smart Recommendations.
    """

    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "ai"

    def get(self, request):
        company = request.user.company
        cfg = get_ai_provider_config(company)

        from apps.customers.models import Customer
        from apps.deals.models import Deal
        from apps.leads.models import Lead
        from apps.tasks.models import Task

        lead_scores = []
        if user_has_permission(request.user, "leads", "view"):
            for l in Lead.objects.filter(company=company).exclude(status__in=["converted", "lost"]).order_by("-score")[:8]:
                lead_scores.append({
                    "id": str(l.id),
                    "name": l.full_name,
                    "company": l.company_name,
                    "score": l.score,
                    "status": l.status,
                    "estimated_value": float(l.estimated_value),
                    "recommendation": "High priority outreach" if l.score >= 70 else "Continue nurturing",
                })

        churn_watch = []
        if user_has_permission(request.user, "customers", "view"):
            for c in Customer.objects.filter(company=company).order_by("health_score")[:8]:
                churn_watch.append({
                    "id": str(c.id),
                    "name": c.name,
                    "health_score": c.health_score,
                    "churn_risk": c.churn_risk,
                    "lifetime_value": float(c.lifetime_value),
                    "journey_stage": c.journey_stage,
                })

        forecast = {"verified_won": 0.0, "open_unweighted": 0.0, "weighted_estimate": 0.0}
        if user_has_permission(request.user, "deals", "view"):
            deals = Deal.objects.filter(company=company)
            open_deals = deals.filter(status="open")
            forecast = {
                "verified_won": float(deals.filter(status="won").aggregate(s=Sum("value"))["s"] or 0),
                "open_unweighted": float(open_deals.aggregate(s=Sum("value"))["s"] or 0),
                "weighted_estimate": float(sum((d.weighted_value for d in open_deals), Decimal("0.00"))),
            }

        recent_history = AIInteractionLogSerializer(
            AIInteractionLog.objects.filter(company=company, user=request.user)[:15], many=True
        ).data

        return Response({
            "ai_provider_status": {
                "configured": cfg["configured"],
                "provider": cfg["provider"],
                "model": cfg.get("model", ""),
                "message": cfg.get("message") or f"Active AI Provider: {cfg['provider']}",
            },
            "data_disclaimer": (
                "Metrics below are computed directly from verified database records using deterministic CRM scoring rules. "
                "Generative AI predictions & drafting require an active configured AI provider."
            ),
            "lead_priority_ranking": lead_scores,
            "customer_churn_watchlist": churn_watch,
            "sales_forecast_telemetry": forecast,
            "recent_interactions": recent_history,
        })
