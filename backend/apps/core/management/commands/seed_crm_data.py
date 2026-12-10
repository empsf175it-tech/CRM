from datetime import timedelta
from decimal import Decimal
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, User, UserPreference
from apps.accounts.services import ensure_system_permissions_and_roles
from apps.automation.models import Automation, AutomationAction, AutomationTrigger
from apps.calendar.models import CalendarEvent, Meeting
from apps.communications.models import ChatMessage, ChatRoom, CommunicationLog, EmailTemplate
from apps.companies.models import Branch, Company, Department, Team
from apps.contacts.models import Contact
from apps.customers.models import Customer, CustomerCategory, CustomerRelationship, CustomerSegment
from apps.deals.models import Deal, DealStageHistory
from apps.deals.services import create_default_pipeline_for_company
from apps.documents.models import Document, DocumentCategory, DocumentVersion
from apps.employees.models import AttendanceRecord, EmployeeProfile
from apps.finance.models import Invoice, InvoiceItem, Payment, TaxRate
from apps.integrations.models import CustomField, CustomModule, CustomModuleRecord
from apps.leads.models import Lead, LeadAssignmentRule, LeadNote, LeadSource
from apps.marketing.models import CampaignAudience, EmailSequence, LandingPage, MarketingCampaign, WebForm
from apps.notifications.models import Notification
from apps.reports.models import SavedReport
from apps.support.models import KnowledgeBaseArticle, SupportTicket, TicketComment
from apps.tasks.models import Activity, Task


class Command(BaseCommand):
    help = "Seed Meridian CRM with rich, multi-tenant enterprise sample data."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Seeding system permissions and roles...")
        roles = ensure_system_permissions_and_roles()

        # Tenant 1: Meridian Dynamics Corp
        company, created = Company.objects.get_or_create(
            slug="meridian-dynamics",
            defaults={
                "name": "Meridian Dynamics Corp",
                "industry": "Enterprise Cloud Software",
                "email": "ops@meridian.io",
                "phone": "+1 (415) 890-4200",
                "website": "https://meridian.io",
                "address_line1": "548 Market Street, Suite 400",
                "city": "San Francisco",
                "state": "CA",
                "country": "United States",
                "postal_code": "94104",
                "tax_id": "US-94-3829104",
                "default_currency": "USD",
                "default_tax_rate": Decimal("8.50"),
                "invoice_prefix": "MRD",
            },
        )
        if not created and Lead.objects.filter(company=company).exists():
            self.stdout.write(self.style.WARNING("Sample data already seeded for Meridian Dynamics Corp."))
            return

        hq, _ = Branch.objects.get_or_create(
            company=company, name="San Francisco HQ",
            defaults={"code": "SF-HQ", "city": "San Francisco", "country": "United States", "is_headquarters": True},
        )
        london, _ = Branch.objects.get_or_create(
            company=company, name="EMEA London Hub",
            defaults={"code": "LDN-01", "city": "London", "country": "United Kingdom"},
        )
        singapore, _ = Branch.objects.get_or_create(
            company=company, name="APAC Singapore Center",
            defaults={"code": "SGP-01", "city": "Singapore", "country": "Singapore"},
        )

        # Departments
        dept_sales, _ = Department.objects.get_or_create(company=company, name="Enterprise Sales", defaults={"branch": hq, "code": "SLS"})
        dept_mkt, _ = Department.objects.get_or_create(company=company, name="Growth Marketing", defaults={"branch": hq, "code": "MKT"})
        dept_sup, _ = Department.objects.get_or_create(company=company, name="Customer Success", defaults={"branch": london, "code": "CS"})
        dept_fin, _ = Department.objects.get_or_create(company=company, name="Finance & Operations", defaults={"branch": hq, "code": "FIN"})

        def make_user(email, pwd, first, last, role_slug, title, branch, dept, is_super=False):
            u, u_created = User.objects.get_or_create(
                email=email,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "job_title": title,
                    "company": company,
                    "branch": branch,
                    "department": dept,
                    "role": roles[role_slug],
                    "role_slug": role_slug,
                    "is_active": True,
                    "is_email_verified": True,
                    "is_staff": is_super,
                    "is_superuser": is_super,
                },
            )
            if u_created:
                u.set_password(pwd)
                u.save()
            UserPreference.objects.get_or_create(user=u, defaults={"theme": "dark", "accent_color": "#6366f1"})
            return u

        admin_u = make_user("admin@meridian.io", "Meridian@2026!", "Alexander", "Vance", "super_admin", "Chief Executive Officer", hq, dept_sales, is_super=True)
        sales_mgr = make_user("elena.rostova@meridian.io", "Meridian@2026!", "Elena", "Rostova", "sales_manager", "VP of Global Sales", hq, dept_sales)
        sales_exec1 = make_user("marcus.chen@meridian.io", "Meridian@2026!", "Marcus", "Chen", "sales_executive", "Senior Account Executive", hq, dept_sales)
        sales_exec2 = make_user("sofia.alvarez@meridian.io", "Meridian@2026!", "Sofia", "Alvarez", "sales_executive", "Enterprise Account Executive", london, dept_sales)
        mkt_mgr = make_user("priya.nair@meridian.io", "Meridian@2026!", "Priya", "Nair", "marketing_manager", "Head of Growth Marketing", hq, dept_mkt)
        sup_agent = make_user("david.brooks@meridian.io", "Meridian@2026!", "David", "Brooks", "support_agent", "Lead Solutions Engineer", london, dept_sup)
        fin_mgr = make_user("claire.dubois@meridian.io", "Meridian@2026!", "Claire", "Dubois", "finance_manager", "Finance Controller", hq, dept_fin)
        viewer = make_user("viewer@meridian.io", "Meridian@2026!", "Noah", "Patel", "read_only", "Executive Board Observer", hq, dept_fin)

        # Teams & Employee Profiles
        na_team, _ = Team.objects.get_or_create(company=company, name="North America Revenue", defaults={"branch": hq, "department": dept_sales, "lead": sales_mgr})
        na_team.members.set([sales_mgr, sales_exec1, sales_exec2])
        cs_team, _ = Team.objects.get_or_create(company=company, name="Global Customer Success", defaults={"branch": london, "department": dept_sup, "lead": sup_agent})
        cs_team.members.set([sup_agent])

        now = timezone.now()
        today = timezone.localdate()
        for u, target, skills in [
            (admin_u, 150000, ["Executive Strategy", "Enterprise Partnerships"]),
            (sales_mgr, 220000, ["Enterprise SaaS", "Forecasting", "Negotiation"]),
            (sales_exec1, 120000, ["Outbound Discovery", "Mid-Market", "Demos"]),
            (sales_exec2, 130000, ["EMEA Expansion", "RFP Management"]),
            (mkt_mgr, 0, ["Demand Gen", "Lifecycle Automation", "ABM"]),
            (sup_agent, 0, ["API Diagnostics", "SLA Management", "Onboarding"]),
            (fin_mgr, 0, ["Revenue Ops", "Billing Compliance", "FP&A"]),
        ]:
            EmployeeProfile.objects.get_or_create(
                company=company, user=u,
                defaults={"branch": u.branch, "monthly_sales_target": Decimal(target), "skills": skills},
            )
            AttendanceRecord.objects.get_or_create(
                company=company, employee=u, date=today,
                defaults={"branch": u.branch, "check_in": now.replace(hour=9, minute=0), "status": "present", "work_hours": Decimal("7.50")},
            )

        # Pipelines & Stages
        pipeline = create_default_pipeline_for_company(company)
        stages = {s.name: s for s in pipeline.stages.all()}

        # Customer Categories & Segments
        cat_ent, _ = CustomerCategory.objects.get_or_create(company=company, name="Enterprise", defaults={"color": "#6366f1"})
        cat_mid, _ = CustomerCategory.objects.get_or_create(company=company, name="Mid-Market", defaults={"color": "#06b6d4"})
        cat_fin, _ = CustomerCategory.objects.get_or_create(company=company, name="FinTech", defaults={"color": "#10b981"})

        seg_vip, _ = CustomerSegment.objects.get_or_create(company=company, name="High-Value Enterprise (>$50k)", defaults={"rules": {"min_ltv": 50000}})
        seg_risk, _ = CustomerSegment.objects.get_or_create(company=company, name="Retention Watchlist", defaults={"rules": {"churn_risk": "high"}})

        # Customers
        cust_specs = [
            ("Helios Aerospace Systems", "company", "procurement@heliosaero.com", "+1-310-555-0141", "Aerospace", cat_ent, seg_vip, "vip", "advocacy", 94, "low", Decimal("185000"), sales_mgr),
            ("Nordic Quantum Bank", "company", "it-ops@nordicquantum.se", "+46-8-555-0192", "FinTech", cat_fin, seg_vip, "active", "growth", 88, "low", Decimal("142000"), sales_exec2),
            ("Aether Robotics Inc", "company", "hello@aetherrobotics.io", "+1-650-555-0183", "Robotics", cat_ent, seg_vip, "active", "adoption", 82, "low", Decimal("96500"), sales_exec1),
            ("Verve Health Diagnostics", "company", "partners@vervehealth.org", "+1-617-555-0114", "Healthcare", cat_mid, None, "onboarding", "onboarding", 76, "medium", Decimal("54000"), sales_exec1),
            ("Solstice Energy Grid", "company", "digital@solsticegrid.com", "+44-20-7946-0921", "CleanTech", cat_ent, seg_risk, "at_risk", "at_risk", 42, "high", Decimal("78000"), sales_exec2),
            ("Cobalt Logistics Group", "company", "supply@cobaltlogistics.com", "+1-312-555-0177", "Logistics", cat_mid, None, "active", "renewal", 68, "medium", Decimal("63500"), sales_mgr),
            ("Kestrel Media Labs", "company", "studio@kestrelmedia.co", "+1-212-555-0155", "Media", cat_mid, seg_risk, "at_risk", "at_risk", 31, "critical", Decimal("29000"), sales_exec1),
            ("Dr. Julian Mercer", "individual", "j.mercer@merceradvisory.com", "+1-415-555-0166", "Consulting", cat_mid, None, "active", "growth", 85, "low", Decimal("18500"), sales_exec1),
        ]
        customers = []
        for name, ctype, email, phone, ind, cat, seg, st, jst, health, risk, ltv, owner in cust_specs:
            c = Customer.objects.create(
                company=company, branch=owner.branch, created_by=admin_u, updated_by=admin_u,
                name=name, customer_type=ctype, email=email, phone=phone, industry=ind,
                category=cat, segment=seg, status=st, journey_stage=jst,
                health_score=health, engagement_score=min(100, health + 4),
                churn_risk=risk, lifetime_value=ltv, assigned_to=owner,
                last_interaction_at=now - timedelta(days=3 if health > 70 else 48),
                tags=[ind.lower(), st],
            )
            customers.append(c)

        CustomerRelationship.objects.create(
            company=company, from_customer=customers[0], to_customer=customers[2],
            relationship_type="partner", notes="Joint autonomous avionics initiative",
        )

        # Contacts
        contact_specs = [
            (customers[0], "Evelyn", "Shaw", "e.shaw@heliosaero.com", "+1-310-555-1101", "VP of Digital Infrastructure", True, True, sales_mgr),
            (customers[0], "Liam", "O'Connor", "l.oconnor@heliosaero.com", "+1-310-555-1102", "Director of Procurement", False, True, sales_mgr),
            (customers[1], "Freja", "Lindqvist", "f.lindqvist@nordicquantum.se", "+46-8-555-2201", "Chief Technology Officer", True, True, sales_exec2),
            (customers[2], "Kenji", "Takahashi", "kenji@aetherrobotics.io", "+1-650-555-3301", "Head of Platform Engineering", True, True, sales_exec1),
            (customers[3], "Hannah", "Sterling", "h.sterling@vervehealth.org", "+1-617-555-4401", "VP Clinical Operations", True, True, sales_exec1),
            (customers[4], "Oliver", "Grant", "o.grant@solsticegrid.com", "+44-20-7946-5501", "Chief Information Officer", True, True, sales_exec2),
            (customers[5], "Mateo", "Silva", "m.silva@cobaltlogistics.com", "+1-312-555-6601", "Director of Supply Chain", True, False, sales_mgr),
            (customers[6], "Chloe", "Bennett", "chloe@kestrelmedia.co", "+1-212-555-7701", "Managing Producer", True, True, sales_exec1),
        ]
        contacts = []
        for cust, fn, ln, em, ph, title, prim, dm, owner in contact_specs:
            ct = Contact.objects.create(
                company=company, branch=owner.branch, created_by=admin_u, updated_by=admin_u,
                customer=cust, first_name=fn, last_name=ln, email=em, phone=ph,
                job_title=title, is_primary=prim, is_decision_maker=dm, assigned_to=owner,
            )
            contacts.append(ct)

        # Lead Sources & Assignment Rule
        for s_name, s_code in [("Website Inbound", "website"), ("Partner Referral", "referral"), ("LinkedIn Outbound", "linkedin")]:
            LeadSource.objects.get_or_create(company=company, code=s_code, defaults={"name": s_name})
        rule = LeadAssignmentRule.objects.create(
            company=company, branch=hq, name="Default Global Round-Robin", strategy="round_robin", is_active=True
        )
        rule.assignees.set([sales_exec1, sales_exec2, sales_mgr])

        # Leads
        lead_specs = [
            ("Nadia", "Kowalski", "nadia@orionfintech.io", "+1-415-555-9001", "Orion FinTech", "CTO", "referral", "qualified", "urgent", Decimal("95000"), sales_mgr),
            ("Devon", "Wright", "devon@stratoscloud.com", "+1-206-555-9002", "Stratos Cloud", "VP Engineering", "website", "proposal", "high", Decimal("72000"), sales_exec1),
            ("Amara", "Okafor", "amara@luminahealth.co", "+44-20-555-9003", "Lumina Health", "Chief Operating Officer", "linkedin", "contacted", "high", Decimal("64000"), sales_exec2),
            ("Lucas", "Meyer", "l.meyer@bavariamotors.de", "+49-89-555-9004", "Bavaria Precision Motors", "Head of IT", "trade_show", "new", "high", Decimal("110000"), sales_exec2),
            ("Sienna", "Park", "sienna@velvetretail.com", "+1-310-555-9005", "Velvet Omnichannel", "Director of Growth", "web_form", "qualified", "medium", Decimal("45000"), sales_exec1),
            ("Rafael", "Mendes", "rafael@atlasfreight.br", "+55-11-555-9006", "Atlas Global Freight", "Operations Director", "email_campaign", "new", "medium", Decimal("38000"), sales_exec1),
            ("Isla", "MacLeod", "isla@caledoniagrid.uk", "+44-131-555-9007", "Caledonia Renewables", "VP Operations", "partner", "negotiation", "urgent", Decimal("135000"), sales_mgr),
            ("Tariq", "Al-Mansoor", "tariq@crescentcapital.ae", "+971-4-555-9008", "Crescent Capital", "Managing Director", "referral", "converted", "high", Decimal("160000"), sales_mgr),
            ("Chloe", "Vargas", "cvargas@nexamed.io", "+1-512-555-9009", "NexaMed AI", "Product Lead", "website", "contacted", "medium", Decimal("28000"), sales_exec1),
            ("Owen", "Keller", "okeller@ironcladsec.com", "+1-646-555-9010", "Ironclad Cyber", "CISO", "cold_call", "lost", "low", Decimal("52000"), sales_exec2),
        ]
        leads = []
        for idx, (fn, ln, em, ph, comp, title, src, st, prio, val, owner) in enumerate(lead_specs):
            l = Lead(
                company=company, branch=owner.branch, created_by=mkt_mgr, updated_by=owner,
                first_name=fn, last_name=ln, email=em, phone=ph, company_name=comp,
                job_title=title, source=src, status=st, priority=prio, estimated_value=val,
                assigned_to=owner, next_follow_up=now + timedelta(hours=(idx % 4) * 6),
                last_activity_at=now - timedelta(days=idx), response_time_minutes=25 + idx * 12,
                tags=[src, prio],
            )
            l.score = l.calculate_score()
            l.save()
            leads.append(l)
        LeadNote.objects.create(company=company, lead=leads[0], created_by=sales_mgr, content="CTO confirmed Q4 security compliance audit is top priority. Technical demo booked.", is_pinned=True)

        # Deals across stages & past months (for live dashboard charts!)
        deal_specs = [
            ("Helios Global Telemetry License", customers[0], contacts[0], "Won", Decimal("125000"), "won", -45, sales_mgr),
            ("Nordic Quantum Core CRM Rollout", customers[1], contacts[2], "Won", Decimal("98000"), "won", -28, sales_exec2),
            ("Aether Robotics Analytics Add-on", customers[2], contacts[3], "Won", Decimal("64500"), "won", -12, sales_exec1),
            ("Cobalt Fleet Operations Suite", customers[5], contacts[6], "Won", Decimal("48000"), "won", -4, sales_mgr),
            ("Helios EMEA Multi-Branch Expansion", customers[0], contacts[1], "Negotiation", Decimal("140000"), "open", 5, sales_mgr),
            ("Nordic Quantum AI Copilot Upgrade", customers[1], contacts[2], "Proposal Sent", Decimal("75000"), "open", 11, sales_exec2),
            ("Verve Health HIPAA Automation Pack", customers[3], contacts[4], "Meeting Scheduled", Decimal("58000"), "open", 18, sales_exec1),
            ("Solstice Grid Renewal & Recovery", customers[4], contacts[5], "Negotiation", Decimal("82000"), "open", 6, sales_exec2),
            ("Aether Asia-Pacific Seat Expansion", customers[2], contacts[3], "Qualified", Decimal("49000"), "open", 24, sales_exec1),
            ("Cobalt Supplier Portal Integration", customers[5], contacts[6], "New Opportunity", Decimal("36000"), "open", 35, sales_exec1),
            ("Kestrel Legacy Contract Upsell", customers[6], contacts[7], "Lost", Decimal("32000"), "lost", -15, sales_exec1),
        ]
        deals = []
        for title, cust, ct, st_name, val, dstatus, day_offset, owner in deal_specs:
            st_obj = stages[st_name]
            d = Deal.objects.create(
                company=company, branch=owner.branch, created_by=owner, updated_by=owner,
                title=title, customer=cust, contact=ct, pipeline=pipeline, stage=st_obj,
                value=val, currency="USD", probability=st_obj.probability, status=dstatus,
                priority="high" if val >= Decimal("75000") else "medium",
                expected_close_date=today + timedelta(days=day_offset),
                actual_close_date=(today + timedelta(days=day_offset)) if dstatus != "open" else None,
                assigned_to=owner,
            )
            if day_offset < 0:
                Deal.objects.filter(id=d.id).update(created_at=now + timedelta(days=day_offset - 5))
            DealStageHistory.objects.create(company=company, deal=d, to_stage=st_obj, changed_by=owner, notes="Initial stage")
            deals.append(d)

        # Tasks & Activities
        task_specs = [
            ("Send redlined MSA to Helios Legal", "follow_up", "urgent", "in_progress", now + timedelta(hours=3), sales_mgr, None, customers[0], deals[4]),
            ("Prepare technical architecture deck for Orion FinTech", "task", "high", "todo", now + timedelta(hours=5), sales_exec1, leads[0], None, None),
            ("Executive renewal rescue call with Solstice Energy", "call", "urgent", "todo", now - timedelta(hours=4), sales_exec2, None, customers[4], deals[7]),
            ("Review Q4 marketing attribution funnel", "task", "medium", "todo", now + timedelta(days=2), mkt_mgr, None, None, None),
            ("Reconcile overdue invoice reminder for Kestrel Media", "email", "high", "todo", now + timedelta(hours=6), fin_mgr, None, customers[6], None),
            ("Complete SSO onboarding checklist for Verve Health", "task", "medium", "completed", now - timedelta(days=1), sup_agent, None, customers[3], deals[6]),
        ]
        for t_title, t_type, prio, st, due, owner, ld, cust, dl in task_specs:
            Task.objects.create(
                company=company, branch=owner.branch, created_by=admin_u, updated_by=owner,
                title=t_title, task_type=t_type, priority=prio, status=st,
                due_date=due, assigned_to=owner, lead=ld, customer=cust, deal=dl,
                completed_at=now if st == "completed" else None,
            )

        for act_title, act_type, desc, u, cust in [
            ("Closed $125k Enterprise License with Helios Aerospace", "deal_update", "Signed 24-month enterprise agreement.", sales_mgr, customers[0]),
            ("Discovery Call with Nadia Kowalski (Orion FinTech)", "call", "Confirmed 450 seat requirement and PostgreSQL deployment.", sales_mgr, None),
            ("Quarterly Business Review with Nordic Quantum Bank", "meeting", "NPS 9/10; explored AI assistant rollout for Q1.", sales_exec2, customers[1]),
            ("Escalation Triage for Solstice Energy Grid", "note", "Assigned dedicated solutions engineer to resolve webhook latency.", sup_agent, customers[4]),
        ]:
            Activity.objects.create(company=company, created_by=u, updated_by=u, title=act_title, activity_type=act_type, description=desc, customer=cust)

        # Calendar Events & Meetings
        for m_title, hours_from_now, loc, link, org, cust, dl in [
            ("Helios EMEA Expansion Final Negotiation", 4, "Zoom Enterprise", "https://meet.meridian.io/helios-emea", sales_mgr, customers[0], deals[4]),
            ("Verve Health HIPAA Architecture Review", 26, "Google Meet", "https://meet.meridian.io/verve-hipaa", sales_exec1, customers[3], deals[6]),
            ("Solstice Grid Executive Alignment", 50, "London HQ Boardroom", "", sales_exec2, customers[4], deals[7]),
            ("Weekly Global Revenue Pipeline Sync", 74, "SF HQ Amphitheater", "https://meet.meridian.io/rev-sync", admin_u, None, None),
        ]:
            st_t = now + timedelta(hours=hours_from_now)
            en_t = st_t + timedelta(hours=1)
            ev = CalendarEvent.objects.create(
                company=company, branch=org.branch, created_by=org, updated_by=org,
                title=m_title, event_type="meeting", start_time=st_t, end_time=en_t,
                location=loc, color="#06b6d4", owner=org, customer=cust, deal=dl,
            )
            mt = Meeting.objects.create(
                company=company, branch=org.branch, created_by=org, updated_by=org,
                title=m_title, agenda="Align on milestones, pricing, and deployment timeline.",
                start_time=st_t, end_time=en_t, location=loc, meeting_link=link,
                organizer=org, customer=cust, deal=dl, calendar_event=ev,
            )
            mt.attendees.set([org, admin_u])

        # Communications & Team Chat
        EmailTemplate.objects.create(
            company=company, created_by=mkt_mgr, name="Executive Discovery Follow-Up", category="sales",
            subject="Next steps following our conversation — {{company_name}}",
            body_html="<p>Hi {{first_name}},</p><p>Thank you for sharing your goals around scaling revenue operations. Attached is the tailored proposal we discussed.</p>",
            variables=["first_name", "company_name"],
        )
        EmailTemplate.objects.create(
            company=company, created_by=sup_agent, name="Customer Health Check-In", category="onboarding",
            subject="Checking in on your Meridian CRM rollout",
            body_html="<p>Hi {{first_name}},</p><p>Just checking in to make sure your team is seeing rapid adoption across sales and support workflows.</p>",
            variables=["first_name"],
        )
        CommunicationLog.objects.create(
            company=company, created_by=sales_mgr, channel="call", direction="outbound",
            subject="Contract terms alignment call", content="Reviewed annual billing schedule and 99.95% SLA addendum.",
            recipient_address="+1-310-555-1101", duration_seconds=1420, call_outcome="Positive — ready for sign-off",
            customer=customers[0], deal=deals[4],
        )
        room_hq = ChatRoom.objects.create(company=company, created_by=admin_u, name="Executive Command", description="Cross-functional leadership updates")
        room_hq.members.set([admin_u, sales_mgr, sales_exec1, mkt_mgr, fin_mgr])
        room_deals = ChatRoom.objects.create(company=company, created_by=sales_mgr, name="Enterprise Deal Desk", description="Pricing approvals and closing support")
        room_deals.members.set([admin_u, sales_mgr, sales_exec1, sales_exec2, fin_mgr])
        ChatMessage.objects.create(company=company, room=room_deals, sender=sales_mgr, content="Helios EMEA $140k expansion is in final legal review — targeting signature Friday!")
        ChatMessage.objects.create(company=company, room=room_deals, sender=fin_mgr, content="Approved multi-currency EUR/USD invoicing terms for Helios and Nordic Quantum.")

        # Marketing
        aud_ent = CampaignAudience.objects.create(
            company=company, created_by=mkt_mgr, name="Qualified Enterprise Leads",
            target_type="leads", filter_criteria={"min_score": 50},
        )
        aud_ent.estimated_size = len(aud_ent.compute_recipients())
        aud_ent.save(update_fields=["estimated_size"])

        camp1 = MarketingCampaign.objects.create(
            company=company, created_by=mkt_mgr, name="Q4 Enterprise AI Operations Launch",
            channel="email", status="active", audience=aud_ent,
            subject_line="Unify Sales, Finance & Automation in One Platform",
            budget=Decimal("18000"), spent=Decimal("12400"), revenue_generated=Decimal("114000"),
            sent_count=2400, delivered_count=2360, open_count=1180, click_count=342, conversion_count=48,
            launched_at=now - timedelta(days=14),
        )
        MarketingCampaign.objects.create(
            company=company, created_by=mkt_mgr, name="EMEA FinTech Executive Roundtable",
            channel="webinar", status="completed", audience=aud_ent,
            budget=Decimal("9500"), spent=Decimal("9200"), revenue_generated=Decimal("78000"),
            sent_count=850, delivered_count=840, open_count=510, click_count=195, conversion_count=29,
            launched_at=now - timedelta(days=35),
        )
        EmailSequence.objects.create(
            company=company, created_by=mkt_mgr, name="Inbound Enterprise Nurture (3-Step)",
            trigger_event="lead_created", enrolled_count=142,
            steps=[
                {"delay_days": 0, "subject": "Welcome to Meridian — Executive Architecture Brief"},
                {"delay_days": 3, "subject": "How Helios Aerospace cut deal cycle time by 34%"},
                {"delay_days": 7, "subject": "Ready for a custom workflow walkthrough?"},
            ],
        )
        LandingPage.objects.create(
            company=company, created_by=mkt_mgr, title="Enterprise Revenue OS Demo",
            headline="Replace Fragmented Tools with One Unified CRM",
            subheadline="Built for multi-branch enterprises demanding precision analytics and workflow automation.",
            campaign=camp1, is_published=True, views_count=1840, submissions_count=126,
        )
        WebForm.objects.create(
            company=company, created_by=mkt_mgr, name="Enterprise Demo Request Form",
            description="Captures inbound demo requests directly into the Meridian Leads pipeline.",
            fields_schema=[
                {"name": "first_name", "label": "First Name", "type": "text", "required": True},
                {"name": "last_name", "label": "Last Name", "type": "text", "required": True},
                {"name": "email", "label": "Work Email", "type": "email", "required": True},
                {"name": "company_name", "label": "Company", "type": "text", "required": True},
                {"name": "phone", "label": "Phone", "type": "text", "required": False},
            ],
        )

        # Support Tickets & Knowledge Base
        t1 = SupportTicket.objects.create(
            company=company, branch=london, created_by=sup_agent, customer=customers[4], contact=contacts[5],
            subject="Webhook delivery latency exceeding 5 seconds on EU region",
            description="Solstice Energy reports webhook callbacks delayed during peak morning batch runs.",
            status="in_progress", priority="urgent", category="technical", assigned_to=sup_agent,
            response_time_minutes=14,
        )
        TicketComment.objects.create(company=company, ticket=t1, author=sup_agent, content="Identified Redis queue worker saturation on eu-west-2; scaling worker concurrency.", is_internal=True)
        SupportTicket.objects.create(
            company=company, branch=hq, created_by=sup_agent, customer=customers[0], contact=contacts[0],
            subject="Add 25 additional enterprise seats for San Francisco HQ",
            description="Requesting immediate seat provisioning for Q4 incoming sales cohort.",
            status="open", priority="high", category="billing", assigned_to=fin_mgr,
            response_time_minutes=22,
        )
        SupportTicket.objects.create(
            company=company, branch=hq, created_by=sup_agent, customer=customers[1], contact=contacts[2],
            subject="SSO SAML 2.0 certificate rotation walkthrough",
            description="Successfully rotated IdP certificate with zero downtime.",
            status="resolved", priority="medium", category="onboarding", assigned_to=sup_agent,
            response_time_minutes=18, resolved_at=now - timedelta(days=2), satisfaction_rating=5,
            customer_feedback="Outstanding zero-downtime support from David and team!",
        )
        for kb_title, kb_cat, kb_sum, kb_body in [
            ("Configuring Multi-Branch Role Permissions", "Security & RBAC", "Step-by-step guide to isolating branch records and assigning custom roles.", "Navigate to Settings -> Roles & Permissions to customize module-level view, create, edit, delete, and export rules."),
            ("Building Loop-Safe Workflow Automations", "Automation", "Best practices for triggers, conditions, and actions in the visual workflow builder.", "Every automation workflow executes asynchronously via Celery with automatic 60-second deduplication and depth guards."),
            ("Generating Tax-Compliant PDF Invoices", "Finance", "Configure company tax rates, prefixes, and automated overdue reminders.", "Set default tax rates in Finance -> Tax Rates. Invoices calculate line totals using precision Decimal arithmetic."),
        ]:
            KnowledgeBaseArticle.objects.create(company=company, created_by=sup_agent, title=kb_title, category=kb_cat, summary=kb_sum, content=kb_body, views_count=128, helpful_count=41)

        # Finance: Tax Rates, Invoices, Items & Payments
        TaxRate.objects.get_or_create(company=company, name="US Standard SaaS Tax", defaults={"rate": Decimal("8.50"), "is_default": True})
        TaxRate.objects.get_or_create(company=company, name="UK / EU VAT", defaults={"rate": Decimal("20.00")})

        inv_specs = [
            (customers[0], deals[0], "sent", today - timedelta(days=30), today, Decimal("8.50"), [("Meridian Enterprise Annual Platform (250 seats)", Decimal("1"), Decimal("115000")), ("Dedicated Solutions Architect Onboarding", Decimal("1"), Decimal("10000"))], Decimal("135625")),
            (customers[1], deals[1], "sent", today - timedelta(days=20), today + timedelta(days=10), Decimal("0.00"), [("Nordic Quantum Core CRM Enterprise", Decimal("1"), Decimal("98000"))], Decimal("98000")),
            (customers[2], deals[2], "sent", today - timedelta(days=10), today + timedelta(days=20), Decimal("8.50"), [("Analytics & AI Telemetry Add-On", Decimal("1"), Decimal("64500"))], Decimal("35000")),
            (customers[6], None, "overdue", today - timedelta(days=45), today - timedelta(days=15), Decimal("8.50"), [("Quarterly Platform Subscription", Decimal("1"), Decimal("14500"))], Decimal("0")),
            (customers[5], deals[3], "draft", today, today + timedelta(days=30), Decimal("8.50"), [("Cobalt Fleet Operations Suite", Decimal("1"), Decimal("48000"))], Decimal("0")),
        ]
        for cust, dl, st, issue_d, due_d, tax_r, items_list, paid_amt in inv_specs:
            inv = Invoice.objects.create(
                company=company, branch=hq, created_by=fin_mgr, updated_by=fin_mgr,
                customer=cust, deal=dl, status=st, issue_date=issue_d, due_date=due_d,
                currency="USD", tax_rate=tax_r,
            )
            for desc, qty, price in items_list:
                InvoiceItem.objects.create(invoice=inv, description=desc, quantity=qty, unit_price=price)
            inv.recalculate_totals()
            if paid_amt > 0:
                pay_amount = min(paid_amt, inv.total_amount)
                Payment.objects.create(
                    company=company, branch=hq, created_by=fin_mgr, updated_by=fin_mgr,
                    invoice=inv, customer=cust, amount=pay_amount, currency="USD",
                    payment_method="wire", status="completed", payment_date=issue_d + timedelta(days=3),
                    transaction_reference=f"WIRE-{inv.invoice_number}",
                )
                inv.recalculate_totals()

        # Documents
        doc_cat, _ = DocumentCategory.objects.get_or_create(company=company, name="Enterprise Contracts", defaults={"color": "#6366f1"})
        sample_doc = Document.objects.create(
            company=company, branch=hq, created_by=sales_mgr, updated_by=sales_mgr,
            title="Helios Aerospace Master Service Agreement (2026)",
            description="Signed enterprise SLA and data processing addendum.",
            category=doc_cat, access_level="company", customer=customers[0], deal=deals[0],
            file=ContentFile(b"MERIDIAN DYNAMICS CORP - MASTER SERVICE AGREEMENT\nCustomer: Helios Aerospace Systems\nStatus: Executed\n", name="Helios_MSA_2026.txt"),
        )
        DocumentVersion.objects.create(
            company=company, document=sample_doc, version_number=1, created_by=sales_mgr,
            file=sample_doc.file, file_size=sample_doc.file_size, change_notes="Executed v1.0",
        )

        # Workflow Automations (with visual graph coordinates!)
        auto1 = Automation.objects.create(
            company=company, branch=hq, created_by=admin_u, updated_by=admin_u,
            name="High-Intent Lead Fast-Track",
            description="Automatically creates a 24-hour follow-up task and notifies the sales rep whenever a high-score lead arrives.",
            is_active=True,
            conditions=[{"field": "lead_score", "operator": "gte", "value": 60}],
            graph_json={
                "nodes": [
                    {"id": "n1", "kind": "trigger", "type": "lead_created", "label": "New Lead Created", "x": 60, "y": 120},
                    {"id": "n2", "kind": "condition", "field": "lead_score", "operator": "gte", "value": 60, "label": "Lead Score >= 60", "x": 340, "y": 120},
                    {"id": "n3", "kind": "action", "type": "create_follow_up", "label": "Create 24h Follow-Up", "x": 630, "y": 60, "config": {"due_in_days": 1, "priority": "high"}},
                    {"id": "n4", "kind": "action", "type": "send_notification", "label": "Alert Sales Owner", "x": 630, "y": 200, "config": {"title": "Hot Lead Ready for Outreach"}},
                ],
                "edges": [
                    {"from": "n1", "to": "n2"},
                    {"from": "n2", "to": "n3"},
                    {"from": "n2", "to": "n4"},
                ],
            },
        )
        AutomationTrigger.objects.create(company=company, automation=auto1, trigger_type="lead_created")
        AutomationAction.objects.create(company=company, automation=auto1, action_type="create_follow_up", order=1, config={"due_in_days": 1, "priority": "high"})
        AutomationAction.objects.create(company=company, automation=auto1, action_type="send_notification", order=2, config={"title": "Hot Lead Ready for Outreach"})

        auto2 = Automation.objects.create(
            company=company, branch=hq, created_by=admin_u, updated_by=admin_u,
            name="Enterprise Deal Won Onboarding",
            description="Triggers customer success onboarding kickoff task and leadership alert when any deal >= $25k closes Won.",
            is_active=True,
            conditions=[{"field": "deal_value", "operator": "gte", "value": 25000}],
            graph_json={
                "nodes": [
                    {"id": "n1", "kind": "trigger", "type": "deal_won", "label": "Deal Won", "x": 60, "y": 120},
                    {"id": "n2", "kind": "condition", "field": "deal_value", "operator": "gte", "value": 25000, "label": "Deal Value >= $25,000", "x": 340, "y": 120},
                    {"id": "n3", "kind": "action", "type": "create_task", "label": "Launch CS Onboarding", "x": 630, "y": 120, "config": {"title": "Schedule Customer Onboarding Kickoff", "due_in_days": 2}},
                ],
                "edges": [{"from": "n1", "to": "n2"}, {"from": "n2", "to": "n3"}],
            },
        )
        AutomationTrigger.objects.create(company=company, automation=auto2, trigger_type="deal_won")
        AutomationAction.objects.create(company=company, automation=auto2, action_type="create_task", order=1, config={"title": "Schedule Customer Onboarding Kickoff", "due_in_days": 2})

        # Custom Fields, Saved Reports & Custom Module
        CustomField.objects.get_or_create(company=company, module="lead", slug="budget_authority", defaults={"name": "Budget Authority", "field_type": "select", "options": ["Confirmed", "Evaluating", "Unknown"]})
        CustomField.objects.get_or_create(company=company, module="customer", slug="deployment_region", defaults={"name": "Cloud Region", "field_type": "select", "options": ["US-East", "US-West", "EU-Central", "APAC-SG"]})

        SavedReport.objects.create(company=company, created_by=sales_mgr, name="Q4 Global Pipeline & Win-Loss", report_type="sales", is_shared=True, schedule_frequency="weekly")
        SavedReport.objects.create(company=company, created_by=fin_mgr, name="Monthly Revenue & Collections Audit", report_type="invoices", is_shared=True, schedule_frequency="monthly")

        cmod = CustomModule.objects.create(
            company=company, created_by=admin_u, name="Channel Partners", icon="handshake",
            description="Track strategic reseller and system integrator agreements.",
            schema=[
                {"name": "tier", "label": "Partner Tier", "type": "select", "options": ["Platinum", "Gold", "Silver"]},
                {"name": "region", "label": "Territory", "type": "text"},
                {"name": "commission_pct", "label": "Commission %", "type": "number"},
            ],
        )
        CustomModuleRecord.objects.create(company=company, module=cmod, title="Apex Cloud Integrators", data={"tier": "Platinum", "region": "North America", "commission_pct": 15})

        # Notifications
        Notification.objects.create(
            company=company, recipient=admin_u, category="deal", priority="high",
            title="Helios EMEA Expansion ($140,000) entered Negotiation",
            message="Elena Rostova moved deal to Negotiation stage (85% probability).",
            link="/app/#deals",
        )
        Notification.objects.create(
            company=company, recipient=admin_u, category="ticket", priority="urgent",
            title="Urgent Support Ticket TKT-00001",
            message="Solstice Energy Grid reported EU webhook latency. David Brooks is investigating.",
            link="/app/#support",
        )

        # Tenant 2: Vanguard BioLabs (Demonstrates strict multi-tenant data isolation)
        company2, _ = Company.objects.get_or_create(
            slug="vanguard-biolabs",
            defaults={"name": "Vanguard BioLabs Ltd", "industry": "Biotechnology", "email": "admin@vanguardbio.io", "default_currency": "USD"},
        )
        b2, _ = Branch.objects.get_or_create(company=company2, name="Boston Lab HQ", defaults={"code": "BOS-HQ", "is_headquarters": True})
        create_default_pipeline_for_company(company2)
        u2, u2_created = User.objects.get_or_create(
            email="admin@vanguardbio.io",
            defaults={
                "first_name": "Victoria", "last_name": "Lin", "job_title": "Managing Director",
                "company": company2, "branch": b2, "role": roles["company_admin"], "role_slug": "company_admin",
                "is_active": True, "is_email_verified": True,
            },
        )
        if u2_created:
            u2.set_password("Vanguard@2026!")
            u2.save()
        UserPreference.objects.get_or_create(user=u2)
        Lead.objects.create(
            company=company2, branch=b2, created_by=u2, first_name="Confidential", last_name="BioLead",
            email="secret@genomics.org", company_name="Genomics Partner", source="referral", score=88, estimated_value=Decimal("250000"),
        )

        self.stdout.write(self.style.SUCCESS("Meridian CRM sample enterprise data seeded successfully!"))
        self.stdout.write("Demo Admin Login:  admin@meridian.io / Meridian@2026!")
        self.stdout.write("Sales Manager:     elena.rostova@meridian.io / Meridian@2026!")
        self.stdout.write("Tenant 2 Admin:    admin@vanguardbio.io / Vanguard@2026!")
