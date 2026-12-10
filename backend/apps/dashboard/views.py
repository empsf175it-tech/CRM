from datetime import datetime, timedelta
from decimal import Decimal
from django.db.models import Avg, Count, F, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserPreference
from apps.core.permissions import HasModulePermission


def _resolve_date_range(request):
    now = timezone.now()
    period = request.query_params.get("period", "month").lower()
    if period == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif period == "week":
        start = now - timedelta(days=7)
        end = now
    elif period == "quarter":
        start = now - timedelta(days=90)
        end = now
    elif period == "year":
        start = now - timedelta(days=365)
        end = now
    elif period == "custom":
        s_str = request.query_params.get("start_date")
        e_str = request.query_params.get("end_date")
        try:
            start = timezone.make_aware(datetime.strptime(s_str, "%Y-%m-%d")) if s_str else now - timedelta(days=30)
            end = timezone.make_aware(datetime.strptime(e_str, "%Y-%m-%d") + timedelta(days=1)) if e_str else now
        except ValueError:
            start = now - timedelta(days=30)
            end = now
    else:  # month (default)
        start = now - timedelta(days=30)
        end = now
    return start, end, period


class DashboardOverviewView(APIView):
    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "dashboard"

    def get(self, request):
        user = request.user
        company = user.company
        if not company:
            return Response({"detail": "No company assigned."}, status=400)

        start, end, period = _resolve_date_range(request)
        now = timezone.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        from apps.calendar.models import Meeting
        from apps.customers.models import Customer
        from apps.deals.models import Deal, PipelineStage
        from apps.finance.models import Invoice, Payment
        from apps.leads.models import Lead
        from apps.marketing.models import MarketingCampaign
        from apps.notifications.models import Notification
        from apps.support.models import SupportTicket
        from apps.tasks.models import Activity, Task

        branch_filter = {}
        if user.is_branch_restricted and user.branch_id and user.role_slug not in ("super_admin", "company_admin"):
            branch_filter["branch_id"] = user.branch_id

        customers_qs = Customer.objects.filter(company=company, **branch_filter)
        leads_qs = Lead.objects.filter(company=company, **branch_filter)
        deals_qs = Deal.objects.filter(company=company, **branch_filter)
        tasks_qs = Task.objects.filter(company=company, **branch_filter)
        tickets_qs = SupportTicket.objects.filter(company=company, **branch_filter)
        invoices_qs = Invoice.objects.filter(company=company, **branch_filter)
        payments_qs = Payment.objects.filter(company=company, status="completed", **branch_filter)

        # KPI Metrics (100% live DB calculations)
        total_customers = customers_qs.count()
        total_leads = leads_qs.count()
        active_deals = deals_qs.filter(status="open").count()
        won_deals_revenue = deals_qs.filter(status="won").aggregate(s=Sum("value"))["s"] or Decimal("0.00")
        paid_revenue = payments_qs.aggregate(s=Sum("amount"))["s"] or Decimal("0.00")
        total_revenue = max(paid_revenue, won_deals_revenue)

        monthly_sales = (
            deals_qs.filter(status="won", actual_close_date__gte=month_start.date()).aggregate(s=Sum("value"))["s"]
            or payments_qs.filter(payment_date__gte=month_start.date()).aggregate(s=Sum("amount"))["s"]
            or Decimal("0.00")
        )
        converted_leads = leads_qs.filter(status="converted").count()
        conversion_rate = round((converted_leads / total_leads) * 100, 1) if total_leads else 0.0
        pending_tasks = tasks_qs.filter(status__in=["todo", "in_progress"]).count()
        open_tickets = tickets_qs.filter(status__in=["new", "open", "in_progress", "waiting"]).count()

        # Monthly Revenue Graph (last 6 months)
        six_months_ago = now - timedelta(days=180)
        monthly_deals = (
            deals_qs.filter(status="won", created_at__gte=six_months_ago)
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(revenue=Sum("value"), count=Count("id"))
            .order_by("month")
        )
        monthly_revenue_series = [
            {
                "label": row["month"].strftime("%b %Y"),
                "revenue": float(row["revenue"] or 0),
                "deals": row["count"],
            }
            for row in monthly_deals
        ]

        # Weekly Sales Performance (last 8 weeks)
        eight_weeks_ago = now - timedelta(days=56)
        weekly_deals = (
            deals_qs.filter(created_at__gte=eight_weeks_ago)
            .annotate(week=TruncWeek("created_at"))
            .values("week")
            .annotate(
                won_value=Sum("value", filter=Q(status="won")),
                pipeline_value=Sum("value", filter=Q(status="open")),
                count=Count("id"),
            )
            .order_by("week")
        )
        weekly_sales_series = [
            {
                "label": row["week"].strftime("%d %b"),
                "won_value": float(row["won_value"] or 0),
                "pipeline_value": float(row["pipeline_value"] or 0),
                "count": row["count"],
            }
            for row in weekly_deals
        ]

        # Sales Pipeline Overview
        pipeline_overview = list(
            deals_qs.filter(status="open", stage__isnull=False)
            .values("stage__name", "stage__color", "stage__order")
            .annotate(count=Count("id"), value=Sum("value"))
            .order_by("stage__order")
        )
        for p in pipeline_overview:
            p["value"] = float(p["value"] or 0)

        # Revenue Forecast (Weighted Open Deals)
        weighted_pipeline = Decimal("0.00")
        open_deals_list = deals_qs.filter(status="open").values("value", "probability")
        for d in open_deals_list:
            weighted_pipeline += (d["value"] or Decimal("0")) * Decimal(d["probability"] or 0) / Decimal("100")

        # Lead Conversion Analytics by Source
        lead_sources = list(
            leads_qs.values("source")
            .annotate(
                total=Count("id"),
                converted=Count("id", filter=Q(status="converted")),
                qualified=Count("id", filter=Q(status="qualified")),
            )
            .order_by("-total")
        )

        # Customer Acquisition Trends (last 6 months)
        customer_growth = list(
            customers_qs.filter(created_at__gte=six_months_ago)
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(count=Count("id"))
            .order_by("month")
        )
        customer_growth_series = [
            {"label": row["month"].strftime("%b %Y"), "count": row["count"]}
            for row in customer_growth
        ]

        # Deal Win/Loss Analysis
        win_loss = {
            "won": deals_qs.filter(status="won").count(),
            "lost": deals_qs.filter(status="lost").count(),
            "open": active_deals,
            "won_value": float(won_deals_revenue),
            "lost_value": float(deals_qs.filter(status="lost").aggregate(s=Sum("value"))["s"] or 0),
            "open_value": float(deals_qs.filter(status="open").aggregate(s=Sum("value"))["s"] or 0),
        }

        # Sales Leaderboard / Employee Performance
        leaderboard_rows = (
            deals_qs.filter(status="won", assigned_to__isnull=False)
            .values("assigned_to__id", "assigned_to__first_name", "assigned_to__last_name", "assigned_to__email")
            .annotate(deals_won=Count("id"), revenue=Sum("value"))
            .order_by("-revenue")[:8]
        )
        leaderboard = [
            {
                "user_id": str(r["assigned_to__id"]),
                "name": f"{r['assigned_to__first_name']} {r['assigned_to__last_name']}".strip() or r["assigned_to__email"],
                "deals_won": r["deals_won"],
                "revenue": float(r["revenue"] or 0),
            }
            for r in leaderboard_rows
        ]

        # Marketing Campaign Performance
        campaigns = list(
            MarketingCampaign.objects.filter(company=company)
            .values("id", "name", "status", "budget", "revenue_generated", "sent_count", "open_count", "click_count")
            .order_by("-created_at")[:5]
        )
        for c in campaigns:
            c["id"] = str(c["id"])
            c["budget"] = float(c["budget"] or 0)
            c["revenue_generated"] = float(c["revenue_generated"] or 0)

        # Lists: Recent Activities, Upcoming Meetings, Today's Tasks, Recent Customers, Recent Leads, Notifications
        recent_activities = [
            {
                "id": str(a.id),
                "title": a.title,
                "activity_type": a.activity_type,
                "description": a.description[:140],
                "user_name": a.created_by.full_name if a.created_by else "System",
                "created_at": a.created_at,
            }
            for a in Activity.objects.filter(company=company).select_related("created_by").order_by("-created_at")[:10]
        ]

        upcoming_meetings = [
            {
                "id": str(m.id),
                "title": m.title,
                "start_time": m.start_time,
                "end_time": m.end_time,
                "location": m.location,
                "meeting_link": m.meeting_link,
                "customer_name": m.customer.name if m.customer else "",
            }
            for m in Meeting.objects.filter(company=company, start_time__gte=now).select_related("customer").order_by("start_time")[:6]
        ]

        today_end = now.replace(hour=23, minute=59, second=59)
        todays_tasks = [
            {
                "id": str(t.id),
                "title": t.title,
                "priority": t.priority,
                "status": t.status,
                "due_date": t.due_date,
                "assigned_to_name": t.assigned_to.full_name if t.assigned_to else "",
            }
            for t in tasks_qs.filter(
                status__in=["todo", "in_progress"], due_date__lte=today_end
            ).select_related("assigned_to").order_by("due_date")[:8]
        ]

        recent_customers = [
            {
                "id": str(c.id),
                "name": c.name,
                "industry": c.industry,
                "status": c.status,
                "health_score": c.health_score,
                "lifetime_value": float(c.lifetime_value),
                "created_at": c.created_at,
            }
            for c in customers_qs.order_by("-created_at")[:6]
        ]

        recent_leads = [
            {
                "id": str(l.id),
                "full_name": l.full_name,
                "company_name": l.company_name,
                "source": l.source,
                "status": l.status,
                "score": l.score,
                "estimated_value": float(l.estimated_value),
                "created_at": l.created_at,
            }
            for l in leads_qs.order_by("-created_at")[:6]
        ]

        important_notifications = [
            {
                "id": str(n.id),
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "is_read": n.is_read,
                "created_at": n.created_at,
            }
            for n in Notification.objects.filter(company=company, recipient=user).order_by("-created_at")[:8]
        ]

        pref, _ = UserPreference.objects.get_or_create(user=user)

        return Response({
            "period": period,
            "date_range": {"start": start, "end": end},
            "currency": company.default_currency,
            "kpis": {
                "total_customers": total_customers,
                "total_leads": total_leads,
                "active_deals": active_deals,
                "total_revenue": float(total_revenue),
                "monthly_sales": float(monthly_sales),
                "conversion_rate": conversion_rate,
                "pending_tasks": pending_tasks,
                "open_tickets": open_tickets,
                "weighted_forecast": float(weighted_pipeline),
                "overdue_invoices": invoices_qs.filter(status="overdue").count(),
            },
            "charts": {
                "monthly_revenue": monthly_revenue_series,
                "weekly_sales": weekly_sales_series,
                "pipeline_overview": pipeline_overview,
                "lead_sources": lead_sources,
                "customer_growth": customer_growth_series,
                "win_loss": win_loss,
                "marketing_campaigns": campaigns,
            },
            "widgets": {
                "recent_activities": recent_activities,
                "upcoming_meetings": upcoming_meetings,
                "todays_tasks": todays_tasks,
                "recent_customers": recent_customers,
                "recent_leads": recent_leads,
                "important_notifications": important_notifications,
                "sales_leaderboard": leaderboard,
            },
            "dashboard_layout": pref.dashboard_layout,
        })


class DashboardLayoutView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        return Response({"dashboard_layout": pref.dashboard_layout})

    def put(self, request):
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        layout = request.data.get("dashboard_layout", [])
        if not isinstance(layout, list):
            return Response({"detail": "dashboard_layout must be a list of widget configs."}, status=400)
        pref.dashboard_layout = layout
        pref.save(update_fields=["dashboard_layout", "updated_at"])
        return Response({"dashboard_layout": pref.dashboard_layout})
