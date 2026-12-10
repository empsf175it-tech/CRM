from django.db.models import Count, Q
from apps.accounts.models import User
from apps.leads.models import Lead, LeadAssignmentRule


def assign_lead_automatically(lead: Lead):
    """Assign a lead using company's active round-robin or least-loaded distribution rule."""
    if lead.assigned_to_id:
        return lead.assigned_to

    rules = LeadAssignmentRule.objects.filter(company=lead.company, is_active=True)
    matched_rule = rules.filter(source_filter=lead.source).first() or rules.filter(source_filter="").first()

    if matched_rule:
        candidates = list(matched_rule.assignees.filter(is_active=True).order_by("id"))
        if candidates:
            if matched_rule.strategy == "round_robin":
                next_idx = (matched_rule.last_assigned_index + 1) % len(candidates)
                chosen = candidates[next_idx]
                matched_rule.last_assigned_index = next_idx
                matched_rule.save(update_fields=["last_assigned_index"])
                lead.assigned_to = chosen
                return chosen
            elif matched_rule.strategy == "least_loaded":
                chosen = (
                    User.objects.filter(id__in=[c.id for c in candidates])
                    .annotate(
                        open_leads=Count(
                            "assigned_leads",
                            filter=Q(assigned_leads__is_deleted=False)
                            & ~Q(assigned_leads__status__in=["converted", "lost", "unqualified"]),
                        )
                    )
                    .order_by("open_leads", "id")
                    .first()
                )
                if chosen:
                    lead.assigned_to = chosen
                    return chosen

    # Fallback round-robin across active sales executives in the same company
    sales_reps = list(
        User.objects.filter(
            company=lead.company,
            is_active=True,
            role_slug__in=["sales_executive", "sales_manager"],
        )
        .annotate(
            open_leads=Count(
                "assigned_leads",
                filter=Q(assigned_leads__is_deleted=False)
                & ~Q(assigned_leads__status__in=["converted", "lost", "unqualified"]),
            )
        )
        .order_by("open_leads", "id")
    )
    if sales_reps:
        lead.assigned_to = sales_reps[0]
        return sales_reps[0]
    return None


def find_duplicate_leads(company, email="", phone="", exclude_id=None):
    q = Q()
    if email:
        q |= Q(email__iexact=email.strip())
    if phone and len(phone.strip()) >= 7:
        q |= Q(phone__iexact=phone.strip())
    if not q:
        return Lead.objects.none()
    qs = Lead.objects.filter(company=company).filter(q)
    if exclude_id:
        qs = qs.exclude(id=exclude_id)
    return qs
