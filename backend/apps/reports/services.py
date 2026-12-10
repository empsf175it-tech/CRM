import csv
import io
from datetime import datetime
from decimal import Decimal

import openpyxl
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def run_crm_report(company, report_type: str, start_date=None, end_date=None, group_by=None):
    """Execute real database queries for all 11 enterprise CRM report types."""
    from apps.accounts.models import User
    from apps.customers.models import Customer
    from apps.deals.models import Deal
    from apps.finance.models import Invoice, Payment
    from apps.leads.models import Lead
    from apps.marketing.models import MarketingCampaign
    from apps.support.models import SupportTicket
    from apps.tasks.models import Activity

    def apply_dates(qs, field="created_at"):
        if start_date:
            qs = qs.filter(**{f"{field}__gte": start_date})
        if end_date:
            qs = qs.filter(**{f"{field}__lte": end_date})
        return qs

    if report_type in ("sales", "deals"):
        qs = apply_dates(Deal.objects.filter(company=company).select_related("customer", "stage", "assigned_to"))
        summary = {
            "total_deals": qs.count(),
            "won_deals": qs.filter(status="won").count(),
            "lost_deals": qs.filter(status="lost").count(),
            "open_deals": qs.filter(status="open").count(),
            "total_value": float(qs.aggregate(s=Sum("value"))["s"] or 0),
            "won_value": float(qs.filter(status="won").aggregate(s=Sum("value"))["s"] or 0),
        }
        columns = ["Title", "Customer", "Stage", "Status", "Value", "Probability", "Owner", "Expected Close"]
        rows = [
            [
                d.title,
                d.customer.name if d.customer else "",
                d.stage.name if d.stage else "",
                d.status,
                float(d.value),
                f"{d.probability}%",
                d.assigned_to.full_name if d.assigned_to else "",
                str(d.expected_close_date or ""),
            ]
            for d in qs[:300]
        ]
        chart = list(
            qs.values("status").annotate(count=Count("id"), total=Sum("value"))
        )
        for c in chart:
            c["total"] = float(c["total"] or 0)
        return {"report_type": report_type, "summary": summary, "columns": columns, "rows": rows, "chart": chart}

    elif report_type == "leads":
        qs = apply_dates(Lead.objects.filter(company=company).select_related("assigned_to"))
        total = qs.count()
        converted = qs.filter(status="converted").count()
        summary = {
            "total_leads": total,
            "converted_leads": converted,
            "conversion_rate": round((converted / total) * 100, 1) if total else 0.0,
            "avg_score": round(float(qs.aggregate(a=Avg("score"))["a"] or 0), 1),
            "estimated_pipeline": float(qs.aggregate(s=Sum("estimated_value"))["s"] or 0),
        }
        columns = ["Name", "Company", "Email", "Source", "Status", "Priority", "Score", "Est. Value", "Owner"]
        rows = [
            [
                l.full_name, l.company_name, l.email, l.source, l.status,
                l.priority, l.score, float(l.estimated_value),
                l.assigned_to.full_name if l.assigned_to else "",
            ]
            for l in qs[:300]
        ]
        chart = list(qs.values("source").annotate(count=Count("id"), total=Sum("estimated_value")))
        for c in chart:
            c["total"] = float(c["total"] or 0)
        return {"report_type": report_type, "summary": summary, "columns": columns, "rows": rows, "chart": chart}

    elif report_type == "customers":
        qs = apply_dates(Customer.objects.filter(company=company).select_related("assigned_to", "category"))
        summary = {
            "total_customers": qs.count(),
            "total_ltv": float(qs.aggregate(s=Sum("lifetime_value"))["s"] or 0),
            "avg_health_score": round(float(qs.aggregate(a=Avg("health_score"))["a"] or 0), 1),
            "high_churn_risk": qs.filter(churn_risk__in=["high", "critical"]).count(),
        }
        columns = ["Name", "Type", "Industry", "Status", "Journey Stage", "Health Score", "Churn Risk", "LTV"]
        rows = [
            [
                c.name, c.customer_type, c.industry, c.status, c.journey_stage,
                c.health_score, c.churn_risk, float(c.lifetime_value),
            ]
            for c in qs[:300]
        ]
        chart = list(qs.values("status").annotate(count=Count("id"), total=Sum("lifetime_value")))
        for c in chart:
            c["total"] = float(c["total"] or 0)
        return {"report_type": report_type, "summary": summary, "columns": columns, "rows": rows, "chart": chart}

    elif report_type in ("revenue", "invoices"):
        qs = apply_dates(Invoice.objects.filter(company=company).select_related("customer"), "issue_date")
        summary = {
            "total_invoices": qs.count(),
            "total_billed": float(qs.exclude(status="cancelled").aggregate(s=Sum("total_amount"))["s"] or 0),
            "total_collected": float(qs.exclude(status="cancelled").aggregate(s=Sum("amount_paid"))["s"] or 0),
            "overdue_invoices": qs.filter(status="overdue").count(),
        }
        columns = ["Invoice #", "Customer", "Status", "Issue Date", "Due Date", "Total", "Paid", "Balance"]
        rows = [
            [
                i.invoice_number, i.customer.name, i.status, str(i.issue_date),
                str(i.due_date), float(i.total_amount), float(i.amount_paid), float(i.balance_due),
            ]
            for i in qs[:300]
        ]
        chart = list(qs.values("status").annotate(count=Count("id"), total=Sum("total_amount")))
        for c in chart:
            c["total"] = float(c["total"] or 0)
        return {"report_type": report_type, "summary": summary, "columns": columns, "rows": rows, "chart": chart}

    elif report_type == "payments":
        qs = apply_dates(Payment.objects.filter(company=company).select_related("invoice", "customer"), "payment_date")
        summary = {
            "total_payments": qs.count(),
            "completed_amount": float(qs.filter(status="completed").aggregate(s=Sum("amount"))["s"] or 0),
            "pending_amount": float(qs.filter(status="pending").aggregate(s=Sum("amount"))["s"] or 0),
        }
        columns = ["Date", "Invoice #", "Customer", "Method", "Status", "Amount", "Reference"]
        rows = [
            [
                str(p.payment_date), p.invoice.invoice_number, p.customer.name,
                p.payment_method, p.status, float(p.amount), p.transaction_reference,
            ]
            for p in qs[:300]
        ]
        chart = list(qs.values("payment_method").annotate(count=Count("id"), total=Sum("amount")))
        for c in chart:
            c["total"] = float(c["total"] or 0)
        return {"report_type": report_type, "summary": summary, "columns": columns, "rows": rows, "chart": chart}

    elif report_type == "employees":
        users = User.objects.filter(company=company, is_active=True)
        rows = []
        total_rev = Decimal("0.00")
        for u in users:
            rev = Deal.objects.filter(company=company, assigned_to=u, status="won").aggregate(s=Sum("value"))["s"] or Decimal("0")
            won_c = Deal.objects.filter(company=company, assigned_to=u, status="won").count()
            leads_c = Lead.objects.filter(company=company, assigned_to=u).count()
            tkt_c = SupportTicket.objects.filter(company=company, assigned_to=u, status__in=["resolved", "closed"]).count()
            total_rev += rev
            rows.append([u.full_name, u.email, u.role_slug, won_c, float(rev), leads_c, tkt_c])
        summary = {"active_employees": users.count(), "total_team_revenue": float(total_rev)}
        columns = ["Employee", "Email", "Role", "Deals Won", "Revenue", "Leads Owned", "Tickets Resolved"]
        chart = [{"name": r[0], "total": r[4], "count": r[3]} for r in rows[:10]]
        return {"report_type": report_type, "summary": summary, "columns": columns, "rows": rows, "chart": chart}

    elif report_type == "marketing":
        qs = apply_dates(MarketingCampaign.objects.filter(company=company))
        summary = {
            "total_campaigns": qs.count(),
            "total_budget": float(qs.aggregate(s=Sum("budget"))["s"] or 0),
            "total_revenue": float(qs.aggregate(s=Sum("revenue_generated"))["s"] or 0),
            "total_sent": qs.aggregate(s=Sum("sent_count"))["s"] or 0,
            "total_conversions": qs.aggregate(s=Sum("conversion_count"))["s"] or 0,
        }
        columns = ["Campaign", "Channel", "Status", "Budget", "Revenue", "ROI %", "Sent", "Open Rate %", "Conversions"]
        rows = [
            [
                c.name, c.channel, c.status, float(c.budget), float(c.revenue_generated),
                c.roi_percent, c.sent_count, c.open_rate, c.conversion_count,
            ]
            for c in qs[:300]
        ]
        chart = [{"name": c.name[:24], "total": float(c.revenue_generated), "count": c.conversion_count} for c in qs[:10]]
        return {"report_type": report_type, "summary": summary, "columns": columns, "rows": rows, "chart": chart}

    elif report_type == "support":
        qs = apply_dates(SupportTicket.objects.filter(company=company).select_related("customer", "assigned_to"))
        summary = {
            "total_tickets": qs.count(),
            "open_tickets": qs.filter(status__in=["new", "open", "in_progress", "waiting"]).count(),
            "resolved_tickets": qs.filter(status__in=["resolved", "closed"]).count(),
            "avg_csat": round(float(qs.exclude(satisfaction_rating__isnull=True).aggregate(a=Avg("satisfaction_rating"))["a"] or 0), 2),
        }
        columns = ["Ticket #", "Subject", "Customer", "Category", "Priority", "Status", "Agent", "CSAT"]
        rows = [
            [
                t.ticket_number, t.subject, t.customer.name if t.customer else "",
                t.category, t.priority, t.status,
                t.assigned_to.full_name if t.assigned_to else "", t.satisfaction_rating or "-",
            ]
            for t in qs[:300]
        ]
        chart = list(qs.values("category").annotate(count=Count("id")))
        return {"report_type": report_type, "summary": summary, "columns": columns, "rows": rows, "chart": chart}

    else:  # activities
        qs = apply_dates(Activity.objects.filter(company=company).select_related("created_by", "customer"))
        summary = {"total_activities": qs.count()}
        columns = ["Title", "Type", "User", "Customer", "Outcome", "Performed At"]
        rows = [
            [
                a.title, a.activity_type, a.created_by.full_name if a.created_by else "",
                a.customer.name if a.customer else "", a.outcome, a.performed_at.strftime("%Y-%m-%d %H:%M"),
            ]
            for a in qs[:300]
        ]
        chart = list(qs.values("activity_type").annotate(count=Count("id")))
        return {"report_type": "activities", "summary": summary, "columns": columns, "rows": rows, "chart": chart}


def export_report_response(report_data: dict, fmt: str = "csv", title: str = "CRM Report"):
    columns = report_data["columns"]
    rows = report_data["rows"]
    safe_name = report_data["report_type"]

    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = safe_name.title()[:31]
        ws.append(columns)
        for r in rows:
            ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        resp = HttpResponse(
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="meridian_{safe_name}_report.xlsx"'
        return resp

    if fmt == "pdf":
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=landscape(LETTER), leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=28)
        styles = getSampleStyleSheet()
        elements = [
            Paragraph(f"<b>Meridian CRM — {title}</b>", styles["Heading2"]),
            Spacer(1, 10),
        ]
        summary_text = " | ".join(f"<b>{k.replace('_', ' ').title()}:</b> {v}" for k, v in report_data["summary"].items())
        elements.append(Paragraph(summary_text, styles["Normal"]))
        elements.append(Spacer(1, 12))
        table_data = [columns] + [[str(c)[:36] for c in r] for r in rows[:100]]
        t = Table(table_data, repeatRows=1)
        t.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e1b4b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ])
        )
        elements.append(t)
        doc.build(elements)
        resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="meridian_{safe_name}_report.pdf"'
        return resp

    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="meridian_{safe_name}_report.csv"'
    writer = csv.writer(resp)
    writer.writerow(columns)
    writer.writerows(rows)
    return resp
