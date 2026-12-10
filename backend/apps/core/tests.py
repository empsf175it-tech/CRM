from datetime import timedelta
from decimal import Decimal
import pyotp
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import PasswordResetToken, User
from apps.accounts.services import ensure_system_permissions_and_roles
from apps.automation.models import Automation, AutomationAction, AutomationExecutionLog, AutomationTrigger
from apps.companies.models import Branch, Company
from apps.customers.models import Customer
from apps.deals.models import Deal
from apps.deals.services import create_default_pipeline_for_company
from apps.documents.models import Document
from apps.finance.models import Invoice
from apps.integrations.models import APIKey
from apps.leads.models import Lead
from apps.notifications.models import Notification
from apps.notifications.services import create_notification
from apps.tasks.models import Task


class MeridianEnterpriseCRMTestSuite(TestCase):
    def setUp(self):
        self.roles = ensure_system_permissions_and_roles()

        # Tenant A
        self.company_a = Company.objects.create(name="Alpha Corp", default_currency="USD", invoice_prefix="ALP")
        self.branch_a = Branch.objects.create(company=self.company_a, name="Alpha HQ", is_headquarters=True)
        self.pipeline_a = create_default_pipeline_for_company(self.company_a)

        self.admin_a = User.objects.create_user(
            email="admin@alpha.io", password="StrongPassword123!", first_name="Alice", last_name="Admin",
            company=self.company_a, branch=self.branch_a, role=self.roles["company_admin"], role_slug="company_admin",
            is_email_verified=True,
        )
        self.sales_a = User.objects.create_user(
            email="sales@alpha.io", password="StrongPassword123!", first_name="Sam", last_name="Sales",
            company=self.company_a, branch=self.branch_a, role=self.roles["sales_executive"], role_slug="sales_executive",
        )
        self.viewer_a = User.objects.create_user(
            email="viewer@alpha.io", password="StrongPassword123!", first_name="Vera", last_name="Viewer",
            company=self.company_a, branch=self.branch_a, role=self.roles["read_only"], role_slug="read_only",
        )

        # Tenant B (isolated company)
        self.company_b = Company.objects.create(name="Beta Systems", default_currency="USD", invoice_prefix="BET")
        self.branch_b = Branch.objects.create(company=self.company_b, name="Beta HQ", is_headquarters=True)
        self.pipeline_b = create_default_pipeline_for_company(self.company_b)
        self.admin_b = User.objects.create_user(
            email="admin@beta.io", password="StrongPassword123!", first_name="Bob", last_name="Beta",
            company=self.company_b, branch=self.branch_b, role=self.roles["company_admin"], role_slug="company_admin",
        )

        self.client_a = APIClient()
        self.client_b = APIClient()

    def _auth(self, client, user):
        client.force_authenticate(user=user)

    # 1. Authentication, Registration, Password Reset & 2FA
    def test_registration_login_and_password_reset(self):
        client = APIClient()
        reg = client.post("/api/auth/register/", {
            "email": "founder@gamma.io",
            "password": "GammaPassword2026!",
            "first_name": "Grace",
            "last_name": "Hopper",
            "company_name": "Gamma Tech",
        }, format="json")
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", reg.data["tokens"])
        self.assertTrue(Company.objects.filter(name="Gamma Tech").exists())

        # Login with wrong password fails
        bad = client.post("/api/auth/login/", {"email": "founder@gamma.io", "password": "WrongPassword!"}, format="json")
        self.assertEqual(bad.status_code, status.HTTP_401_UNAUTHORIZED)

        # Forgot & Reset password flow
        forgot = client.post("/api/auth/forgot-password/", {"email": "founder@gamma.io"}, format="json")
        self.assertEqual(forgot.status_code, status.HTTP_200_OK)
        token_obj = PasswordResetToken.objects.filter(user__email="founder@gamma.io").first()
        self.assertIsNotNone(token_obj)

        reset = client.post("/api/auth/reset-password/", {
            "token": token_obj.token,
            "new_password": "NewGammaPassword2026!",
        }, format="json")
        self.assertEqual(reset.status_code, status.HTTP_200_OK)

        # Re-using expired/used token fails
        reuse = client.post("/api/auth/reset-password/", {
            "token": token_obj.token,
            "new_password": "AnotherPassword2026!",
        }, format="json")
        self.assertEqual(reuse.status_code, status.HTTP_400_BAD_REQUEST)

        # Login with new password succeeds
        good = client.post("/api/auth/login/", {"email": "founder@gamma.io", "password": "NewGammaPassword2026!"}, format="json")
        self.assertEqual(good.status_code, status.HTTP_200_OK)

    def test_two_factor_authentication_flow(self):
        self._auth(self.client_a, self.admin_a)
        setup = self.client_a.post("/api/auth/2fa/", {"action": "setup"}, format="json")
        self.assertEqual(setup.status_code, 200)
        secret = setup.data["secret"]
        code = pyotp.TOTP(secret).now()

        enable = self.client_a.post("/api/auth/2fa/", {"action": "enable", "code": code}, format="json")
        self.assertEqual(enable.status_code, 200)

        # Logging in without OTP prompts requires_2fa
        anon = APIClient()
        step1 = anon.post("/api/auth/login/", {"email": "admin@alpha.io", "password": "StrongPassword123!"}, format="json")
        self.assertTrue(step1.data.get("requires_2fa"))

        # Logging in with valid OTP succeeds
        step2 = anon.post("/api/auth/login/", {
            "email": "admin@alpha.io", "password": "StrongPassword123!", "otp_code": pyotp.TOTP(secret).now(),
        }, format="json")
        self.assertEqual(step2.status_code, 200)
        self.assertIn("tokens", step2.data)

    # 2. Role-Based Access Control (Backend Enforcement)
    def test_rbac_backend_enforcement(self):
        # Read-Only user can view leads, but CANNOT create or delete
        self._auth(self.client_a, self.viewer_a)
        get_resp = self.client_a.get("/api/leads/")
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)

        post_resp = self.client_a.post("/api/leads/", {"first_name": "Blocked"}, format="json")
        self.assertEqual(post_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Sales executive can create leads, CANNOT delete invoices or manage API keys
        self._auth(self.client_a, self.sales_a)
        ok_lead = self.client_a.post("/api/leads/", {"first_name": "Allowed", "email": "ok@lead.io"}, format="json")
        self.assertEqual(ok_lead.status_code, status.HTTP_201_CREATED)

        denied_keys = self.client_a.post("/api/settings/api-keys/", {"name": "Hack Key"}, format="json")
        self.assertEqual(denied_keys.status_code, status.HTTP_403_FORBIDDEN)

    # 3. Strict Multi-Tenant Data Isolation
    def test_strict_company_data_isolation(self):
        lead_b = Lead.objects.create(company=self.company_b, first_name="Secret", last_name="BetaLead", email="secret@beta.io")
        cust_b = Customer.objects.create(company=self.company_b, name="Beta Exclusive Client")

        self._auth(self.client_a, self.admin_a)
        # Tenant A list does NOT include Tenant B lead
        leads_a = self.client_a.get("/api/leads/")
        ids = [x["id"] for x in leads_a.data["results"]]
        self.assertNotIn(str(lead_b.id), ids)

        # Direct detail access to Tenant B lead returns 404
        direct = self.client_a.get(f"/api/leads/{lead_b.id}/")
        self.assertEqual(direct.status_code, status.HTTP_404_NOT_FOUND)

        # Global search from Tenant A does NOT leak Tenant B data
        search = self.client_a.get("/api/search/?q=Beta")
        self.assertEqual(search.data["total"], 0)
        self.assertFalse(Customer.objects.filter(company=self.company_a, id=cust_b.id).exists())

    # 4. Lead CRUD, Scoring & Conversion into Customer + Contact + Deal
    def test_lead_crud_and_conversion(self):
        self._auth(self.client_a, self.admin_a)
        create = self.client_a.post("/api/leads/", {
            "first_name": "Clara",
            "last_name": "Oswald",
            "email": "clara@tardis.io",
            "company_name": "Tardis Corp",
            "job_title": "CTO",
            "source": "referral",
            "priority": "urgent",
            "estimated_value": "85000.00",
        }, format="json")
        self.assertEqual(create.status_code, status.HTTP_201_CREATED)
        self.assertGreaterEqual(create.data["score"], 60)
        lead_id = create.data["id"]

        conv = self.client_a.post(f"/api/leads/{lead_id}/convert/", {"create_deal": True}, format="json")
        self.assertEqual(conv.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(conv.data["customer_id"])
        self.assertIsNotNone(conv.data["contact_id"])
        self.assertIsNotNone(conv.data["deal_id"])
        self.assertEqual(Lead.objects.get(id=lead_id).status, "converted")

    # 5. Deals Kanban Stage Move & Forecasting
    def test_deal_move_stage_updates_db_and_customer_ltv(self):
        self._auth(self.client_a, self.admin_a)
        cust = Customer.objects.create(company=self.company_a, name="Nova Corp")
        stage_first = self.pipeline_a.stages.order_by("order").first()
        stage_won = self.pipeline_a.stages.filter(is_won=True).first()

        deal = Deal.objects.create(
            company=self.company_a, title="Nova Platform Deal", customer=cust,
            pipeline=self.pipeline_a, stage=stage_first, value=Decimal("50000.00"), probability=10,
        )
        move = self.client_a.post(f"/api/deals/{deal.id}/move-stage/", {"stage_id": str(stage_won.id)}, format="json")
        self.assertEqual(move.status_code, 200)
        deal.refresh_from_db()
        cust.refresh_from_db()
        self.assertEqual(deal.status, "won")
        self.assertEqual(deal.probability, 100)
        self.assertEqual(cust.lifetime_value, Decimal("50000.00"))

    # 6. Recurring Task Completion
    def test_recurring_task_spawns_next_occurrence(self):
        self._auth(self.client_a, self.admin_a)
        due = timezone.now() + timedelta(days=1)
        task = Task.objects.create(
            company=self.company_a, title="Weekly Sync", due_date=due,
            is_recurring=True, recurrence_rule="weekly", assigned_to=self.admin_a,
        )
        resp = self.client_a.post(f"/api/tasks/{task.id}/complete/", {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Task.objects.filter(company=self.company_a, title="Weekly Sync").count(), 2)

    # 7. Invoice Decimal Math, PDF Generation & Payment Auto-Status Update
    def test_invoice_calculations_pdf_and_payment_status_updates(self):
        self._auth(self.client_a, self.admin_a)
        cust = Customer.objects.create(company=self.company_a, name="Billing Test Co")
        resp = self.client_a.post("/api/invoices/", {
            "customer": str(cust.id),
            "issue_date": timezone.localdate().isoformat(),
            "due_date": (timezone.localdate() + timedelta(days=30)).isoformat(),
            "status": "sent",
            "tax_rate": "10.00",
            "discount_amount": "100.00",
            "items": [
                {"description": "Enterprise Seats", "quantity": "10", "unit_price": "100.00"},
                {"description": "Setup Fee", "quantity": "1", "unit_price": "500.00"},
            ],
        }, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        inv = Invoice.objects.get(id=resp.data["id"])
        # Subtotal = 1500, Discount = 100 -> Taxable = 1400, Tax 10% = 140 -> Total = 1540.00
        self.assertEqual(inv.subtotal, Decimal("1500.00"))
        self.assertEqual(inv.tax_amount, Decimal("140.00"))
        self.assertEqual(inv.total_amount, Decimal("1540.00"))

        # Verify ReportLab PDF export produces valid PDF bytes
        pdf_resp = self.client_a.get(f"/api/invoices/{inv.id}/pdf/")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF"))

        # Partial payment updates status -> partially_paid
        p1 = self.client_a.post("/api/payments/", {"invoice": str(inv.id), "amount": "540.00", "payment_method": "wire"}, format="json")
        self.assertEqual(p1.status_code, status.HTTP_201_CREATED)
        inv.refresh_from_db()
        self.assertEqual(inv.status, "partially_paid")
        self.assertEqual(inv.balance_due, Decimal("1000.00"))

        # Final payment updates status -> paid
        p2 = self.client_a.post("/api/payments/", {"invoice": str(inv.id), "amount": "1000.00", "payment_method": "bank_transfer"}, format="json")
        self.assertEqual(p2.status_code, status.HTTP_201_CREATED)
        inv.refresh_from_db()
        self.assertEqual(inv.status, "paid")
        self.assertEqual(inv.balance_due, Decimal("0.00"))

    # 8. Document Access Permissions & Upload Validation
    def test_document_permissions_and_extension_validation(self):
        self._auth(self.client_a, self.admin_a)
        # Disallowed .exe rejected
        bad_file = SimpleUploadedFile("malware.exe", b"MZ...", content_type="application/octet-stream")
        bad_resp = self.client_a.post("/api/documents/", {"title": "Bad", "file": bad_file}, format="multipart")
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Private document created by Admin A
        good_file = SimpleUploadedFile("secret.txt", b"Top secret contract", content_type="text/plain")
        doc_resp = self.client_a.post("/api/documents/", {
            "title": "Executive Private Contract", "access_level": "private", "file": good_file,
        }, format="multipart")
        self.assertEqual(doc_resp.status_code, status.HTTP_201_CREATED)
        doc_id = doc_resp.data["id"]

        # Sales exec in SAME company cannot access admin's private document
        self._auth(self.client_a, self.sales_a)
        denied = self.client_a.get(f"/api/documents/{doc_id}/download/")
        self.assertEqual(denied.status_code, status.HTTP_404_NOT_FOUND)

    # 9. Workflow Automation Engine Execution
    def test_workflow_automation_triggers_on_lead_creation(self):
        auto = Automation.objects.create(
            company=self.company_a, name="Auto Follow-up High Score", is_active=True,
            conditions=[{"field": "lead_score", "operator": "gte", "value": 40}],
        )
        AutomationTrigger.objects.create(company=self.company_a, automation=auto, trigger_type="lead_created")
        AutomationAction.objects.create(company=self.company_a, automation=auto, action_type="create_follow_up", order=1, config={"title": "Auto Call High Lead"})

        self._auth(self.client_a, self.admin_a)
        res = self.client_a.post("/api/leads/", {
            "first_name": "Auto", "last_name": "Target", "email": "auto@target.io",
            "company_name": "Target Corp", "job_title": "CEO", "source": "referral", "estimated_value": "50000",
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Task.objects.filter(company=self.company_a, title="Auto Call High Lead").exists())
        self.assertTrue(AutomationExecutionLog.objects.filter(automation=auto, status="success").exists())

    # 10. Reports, Notifications, API Key Auth, AI & Unconfigured Providers Honesty
    def test_reports_notifications_apikey_and_ai_honesty(self):
        # API Key authentication
        _, raw_key = APIKey.generate(company=self.company_a, owner=self.admin_a, name="CI Integration")
        api_client = APIClient()
        api_client.credentials(HTTP_X_API_KEY=raw_key)
        rep = api_client.get("/api/reports/generate/?type=sales")
        self.assertEqual(rep.status_code, 200)
        self.assertIn("summary", rep.data)

        # Notification delivery & read
        notif = create_notification(company=self.company_a, recipient=self.admin_a, title="Test Alert", message="Hello")
        self.assertFalse(notif.is_read)
        mark = api_client.post(f"/api/notifications/{notif.id}/mark-read/")
        self.assertEqual(mark.status_code, 200)
        self.assertTrue(Notification.objects.get(id=notif.id).is_read)

        # AI Assistant returns verified CRM data and honestly flags unconfigured LLM provider
        ai_resp = api_client.post("/api/ai/chat/", {"prompt": "Show my highest-value customers"}, format="json")
        self.assertEqual(ai_resp.status_code, 200)
        self.assertFalse(ai_resp.data["ai_configured"])
        self.assertIsNone(ai_resp.data["ai_generated_response"])
        self.assertEqual(ai_resp.data["verified_crm_data"]["intent"], "top_customers")

        # External WhatsApp API does NOT return fake success when unconfigured
        wa_resp = api_client.post("/api/communications/send-whatsapp/", {"to_phone": "+14155551234", "message": "Hi"}, format="json")
        self.assertEqual(wa_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(wa_resp.data["configured"])

    # 11. Dashboard Live Aggregation, Support Tickets, WebForm Capture, Calendar & Frontend Pages
    def test_dashboard_support_webform_calendar_and_frontend_views(self):
        self._auth(self.client_a, self.admin_a)

        # Dashboard returns live DB KPIs & charts
        dash = self.client_a.get("/api/dashboard/?period=month")
        self.assertEqual(dash.status_code, 200)
        self.assertIn("kpis", dash.data)
        self.assertIn("charts", dash.data)
        self.assertIn("widgets", dash.data)

        # Support ticket creation + comment + CSAT
        tkt = self.client_a.post("/api/tickets/", {
            "subject": "Login SSO Inquiry", "description": "Need SAML metadata", "priority": "high",
        }, format="json")
        self.assertEqual(tkt.status_code, status.HTTP_201_CREATED)
        self.assertTrue(tkt.data["ticket_number"].startswith("TKT-"))

        fb = self.client_a.post(f"/api/tickets/{tkt.data['id']}/feedback/", {"satisfaction_rating": 5}, format="json")
        self.assertEqual(fb.status_code, 200)
        self.assertEqual(fb.data["satisfaction_rating"], 5)

        # Calendar meeting creates mirrored calendar event
        now = timezone.now()
        mt = self.client_a.post("/api/calendar/meetings/", {
            "title": "Enterprise Demo",
            "start_time": (now + timedelta(hours=2)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat(),
        }, format="json")
        self.assertEqual(mt.status_code, status.HTTP_201_CREATED)
        self.assertIsNotNone(mt.data["calendar_event"])

        # Public WebForm creates a real CRM Lead
        wf = self.client_a.post("/api/marketing/forms/", {
            "name": "Demo Signup", "fields_schema": [{"name": "email", "type": "email"}],
        }, format="json")
        self.assertEqual(wf.status_code, status.HTTP_201_CREATED)
        anon = APIClient()
        sub = anon.post(f"/api/marketing/forms/{wf.data['slug']}/submit/", {
            "first_name": "Web", "last_name": "Visitor", "email": "web@visitor.io", "company_name": "VisitorCo",
        }, format="json")
        self.assertEqual(sub.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Lead.objects.filter(company=self.company_a, email="web@visitor.io").exists())

        # Frontend HTML entry points serve HTTP 200
        for route in ("/", "/login.html", "/register.html", "/dashboard.html"):
            page = anon.get(route)
            self.assertEqual(page.status_code, 200)

