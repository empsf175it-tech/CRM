# Meridian OS — Enterprise Customer Relationship Management (CRM) SaaS Platform

Meridian OS is a full-stack, multi-tenant, enterprise-level CRM SaaS platform built with **Django 4.2**, **Django REST Framework**, **Django Channels (WebSockets)**, **Celery**, **Redis**, **PostgreSQL**, and a completely custom **HTML5 / CSS3 / Vanilla ES6+ JavaScript** frontend (zero frontend frameworks).

---

## Key Enterprise Capabilities

- **Multi-Tenant Architecture & 10-Role RBAC**: Strict company and branch-level data isolation enforced on every API query, with 10 built-in system roles (`Super Administrator`, `Company Administrator`, `Branch Manager`, `Sales Manager`, `Sales Executive`, `Marketing Manager`, `Support Agent`, `Finance Manager`, `Employee`, `Read-Only User`), custom company roles, and granular `module.action` permissions (`view`, `create`, `edit`, `delete`, `export`, `manage`).
- **Enterprise Authentication & Security**: Registration (auto-provisioning company + HQ branch + default pipeline), JWT + Session CSRF authentication, TOTP Two-Factor Authentication (2FA), expiring email verification and password reset tokens, brute-force login lockout protection, device/session tracking, login history, Fernet-encrypted integration secrets, SHA-256 hashed API keys (`X-API-Key`), rate limiting, and immutable audit logs.
- **Executive Command Center Dashboard**: Live database-calculated KPIs with animated counters, date range filtering (`Today`, `Week`, `Month`, `Quarter`, `Year`, `Custom`), 6 interactive Chart.js visualizations, Sales Leaderboard, Today's Tasks, Upcoming Meetings, and persistent customizable dashboard layouts.
- **Lead, Customer & Contact Management**: Automatic lead scoring, round-robin/least-loaded lead distribution, duplicate scanner, CSV/Excel import & export, one-click Lead-to-Customer+Contact+Deal conversion, 360-degree Customer Profile Inspector, LTV & Health Score recalculation, churn risk tracking, customer journey stages, and account relationship mapping.
- **Visual Drag-and-Drop Sales Pipeline**: Native HTML5 Kanban pipeline with 7 customizable stages, live DB stage updates, deal stage history, weighted forecasting, and win/loss analytics.
- **Tasks, Activities & Interactive Calendar**: Recurring tasks, overdue Celery notifications, task comments & attachments, interactive Monthly/Weekly/Daily calendar views, meeting scheduling, employee availability lookup, and Google Calendar OAuth integration architecture.
- **Multi-Channel Communications & Real-Time Chat**: SMTP email sending with templates & open tracking pixels, call & meeting logs, official Meta WhatsApp Business Cloud API & Twilio SMS integration architecture, and WebSocket-powered Internal Team Chat.
- **Marketing Automation**: Campaigns with live dispatch & ROI calculation, dynamic CRM audience segments, multi-step email sequences, landing pages, and a Web Form Builder with public lead-capture API endpoints.
- **Customer Support & Knowledge Base**: Auto-numbered SLA tickets (`TKT-00001`), public replies vs. internal agent notes, first-response tracking, CSAT 1–5 star ratings, and a searchable Knowledge Base.
- **Financial Management (Invoices & Payments)**: Decimal-precision line-item calculations, configurable tax rates, downloadable ReportLab PDF invoices, transactional payment reconciliation auto-updating invoice statuses (`Draft`, `Sent`, `Partially Paid`, `Paid`, `Overdue`, `Cancelled`), and Stripe/Razorpay gateway initiation architecture.
- **Secure Document Vault**: Access-controlled (`Company`, `Private`, `Restricted`) document uploads with size/extension validation, authenticated downloads, and version history.
- **Employee & Team Operations**: Departments, teams, daily check-in/check-out attendance, sales targets, and live productivity analytics.
- **Reports & Analytics Builder**: 11 live SQL reports (`Sales`, `Leads`, `Customers`, `Revenue`, `Employees`, `Deals`, `Marketing`, `Activities`, `Support`, `Invoices`, `Payments`) with Chart.js visualization, Saved Reports, and one-click **PDF**, **Excel (`.xlsx`)**, and **CSV** exports.
- **Visual Drag-and-Drop Workflow Automation Builder**: Interactive SVG node-and-edge canvas supporting 10 triggers, 7 condition types, and 8 actions executed via Celery with 60-second idempotency deduplication, infinite-loop depth guards, execution logs, and failed-run retry.
- **AI-Powered CRM Assistant & Intelligence Hub**: Permission-scoped conversational assistant supporting configurable external AI providers (`OpenAI`, `Gemini`, `Anthropic`, `Ollama`) via environment variables or encrypted company settings, clearly distinguishing **Verified Database Records** from **AI-Generated Analysis** and honestly reporting when an AI provider is unconfigured.
- **Global Search & Command Palette (`Ctrl+K` / `Cmd+K`)**: Instant permission-scoped search across Leads, Customers, Contacts, Deals, Tasks, Invoices, Support Tickets, Documents, and Employees, plus keyboard shortcuts (`G D`, `G L`, `G C`, `G P`, `G A`, `G I`, `G S`) and Light/Dark/System themes with 6 custom accent colors.

---

## Project Structure

```text
CRM/
├── backend/
│   ├── manage.py
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/                # Django settings, ASGI/WebSockets, Celery, Root URLs
│   └── apps/
│       ├── core/              # Multi-tenant base models, RBAC engine, encryption, audit logs, tests
│       ├── companies/         # Companies, Branches, Departments, Teams
│       ├── accounts/          # Custom User, 10 Roles, Permissions, 2FA, Sessions, Preferences
│       ├── dashboard/         # Live DB KPIs, charts, customizable widget layouts
│       ├── leads/             # Lead scoring, round-robin, duplicates, conversion, CSV/XLSX
│       ├── customers/         # 360° accounts, health scores, churn risk, LTV, segments
│       ├── contacts/          # Contact directory & CSV import/export
│       ├── deals/             # Pipelines, customizable stages, Kanban drag-and-drop, forecasting
│       ├── tasks/             # Tasks, recurring rules, comments, attachments, activities
│       ├── calendar/          # Calendar events, meetings, availability, Google OAuth
│       ├── communications/    # SMTP email, templates, call logs, WhatsApp/SMS, WebSocket chat
│       ├── marketing/         # Campaigns, audiences, drip sequences, landing pages, web forms
│       ├── support/           # Support tickets, internal notes, CSAT, Knowledge Base
│       ├── reports/           # 11 dynamic reports + PDF/Excel/CSV export
│       ├── employees/         # Employee profiles, attendance, productivity analytics
│       ├── finance/           # Invoices, Decimal math, ReportLab PDFs, payments, tax rates
│       ├── documents/         # Permission-enforced document vault & version history
│       ├── notifications/     # Real-time WebSocket & DB notification center
│       ├── automation/        # Visual workflow engine, Celery runner, loop & duplicate guards
│       ├── ai_assistant/      # Permission-scoped AI assistant & configurable LLM connectors
│       └── integrations/      # Fernet-encrypted provider configs, API keys, custom fields/modules, search
├── frontend/
│   ├── index.html             # Enterprise landing portal
│   ├── login.html             # Login, 2FA, Forgot & Reset Password
│   ├── register.html          # New tenant workspace provisioning
│   ├── dashboard.html         # Single-Page Application CRM shell
│   └── assets/
│       ├── css/meridian.css   # Obsidian/Alabaster design system, dark/light/accent themes
│       └── js/                # Pure Vanilla ES6+ API client, UI, charts, WebSockets, 17 modules
├── docs/
│   └── ARCHITECTURE.md
├── scripts/
│   └── start_dev.ps1
├── docker-compose.yml
└── README.md
```

---

## 1. Required Software Installations

- **Python 3.10+** (recommended: 3.10 – 3.12)
- **PostgreSQL 15+** (for production and full SQL deployment)
- **Redis 7+** (for Celery broker, caching, and Channels WebSockets)
- **Docker & Docker Compose** (optional, recommended for one-command PostgreSQL + Redis + Celery + Daphne deployment)

---

## 2. Python Environment & Dependency Setup

```bash
# 1. Create a virtual environment
python -m venv .venv

# 2. Activate virtual environment
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

# 3. Install backend dependencies
pip install -r backend/requirements.txt
```

---

## 3. PostgreSQL Database Creation

Connect to PostgreSQL (`psql -U postgres`) and create the database and user:

```sql
CREATE DATABASE meridian_crm;
CREATE USER meridian_user WITH PASSWORD 'your_strong_password';
ALTER ROLE meridian_user SET client_encoding TO 'utf8';
ALTER ROLE meridian_user SET default_transaction_isolation TO 'read committed';
ALTER ROLE meridian_user SET timezone TO 'UTC';
GRANT ALL PRIVILEGES ON DATABASE meridian_crm TO meridian_user;
```

*(For local evaluation without PostgreSQL installed, set `DB_ENGINE=sqlite` and `CELERY_TASK_ALWAYS_EAGER=True` in `backend/.env`.)*

---

## 4. Environment Variable Configuration

Copy `backend/.env.example` to `backend/.env` and configure your secrets:

```bash
cp backend/.env.example backend/.env
```

Generate a strong Fernet encryption key for storing external integration credentials:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Paste the generated key into `CRM_ENCRYPTION_KEY=` inside `backend/.env`. Never commit `backend/.env` to version control.

---

## 5. Database Migrations, Superuser & Sample Data

```bash
# Apply all relational database migrations
python backend/manage.py migrate

# (Optional) Create a custom Django superuser
python backend/manage.py createsuperuser

# Load rich multi-tenant enterprise sample data (2 isolated tenants, 10 roles, leads, deals, invoices, workflows)
python backend/manage.py seed_crm_data
```

### Seeded Development Accounts
| Role | Email | Password | Tenant |
|---|---|---|---|
| Super Administrator | `admin@meridian.io` | `Meridian@2026!` | Meridian Dynamics Corp |
| Sales Manager | `elena.rostova@meridian.io` | `Meridian@2026!` | Meridian Dynamics Corp |
| Sales Executive | `marcus.chen@meridian.io` | `Meridian@2026!` | Meridian Dynamics Corp |
| Marketing Manager | `priya.nair@meridian.io` | `Meridian@2026!` | Meridian Dynamics Corp |
| Support Agent | `david.brooks@meridian.io` | `Meridian@2026!` | Meridian Dynamics Corp |
| Finance Manager | `claire.dubois@meridian.io` | `Meridian@2026!` | Meridian Dynamics Corp |
| Read-Only Observer | `viewer@meridian.io` | `Meridian@2026!` | Meridian Dynamics Corp |
| Tenant B Admin (Isolation Test) | `admin@vanguardbio.io` | `Vanguard@2026!` | Vanguard BioLabs Ltd |

---

## 6. Starting the Backend & Frontend

Django + Daphne ASGI serves both the REST API, WebSockets, OpenAPI Docs, and the pure Vanilla JS frontend seamlessly on the same origin:

```bash
# Development server (HTTP + WebSockets via Daphne/ASGI)
python backend/manage.py runserver 127.0.0.1:8000
```

Or on Windows PowerShell:
```powershell
.\scripts\start_dev.ps1
```

Then open in your browser:
- **Landing Portal**: `http://127.0.0.1:8000/`
- **Login Page**: `http://127.0.0.1:8000/login.html`
- **CRM Application**: `http://127.0.0.1:8000/dashboard.html`
- **Interactive Swagger / OpenAPI Docs**: `http://127.0.0.1:8000/api/docs/`
- **Django Admin**: `http://127.0.0.1:8000/django-admin/`

To run Celery worker & scheduler separately when Redis is running (`CELERY_TASK_ALWAYS_EAGER=False`):
```bash
cd backend
celery -A config worker -l info
celery -A config beat -l info
```

---

## 7. Running Automated Tests

```bash
python backend/manage.py test apps.core.tests --verbosity=2
```

The automated test suite validates:
- Registration, Login, Password Reset & Token Expiration, and TOTP 2FA verification
- Backend RBAC enforcement (read-only & role restrictions)
- Strict multi-tenant isolation across API lists, detail lookups, and global search
- Lead CRUD, scoring, and Lead-to-Customer/Contact/Deal conversion
- Deal Kanban stage transitions and Customer LTV updates
- Recurring Task spawning on completion
- Invoice Decimal arithmetic, ReportLab PDF generation, and Payment auto-reconciliation
- Document permission isolation and file extension validation
- Workflow Automation execution via triggers, conditions, and actions
- Reporting engine, API Key (`X-API-Key`) authentication, Notifications, AI provider honesty, and External Messaging honesty

---

## 8. Configuring External Integrations

External integrations can be configured either via environment variables in `backend/.env` or per-company inside **Settings → Integrations** (where secrets are encrypted at rest with Fernet):

- **AI Assistant**: Set `AI_PROVIDER` (`openai`, `gemini`, `anthropic`, or `ollama`), `AI_API_KEY`, and optionally `AI_MODEL` / `AI_API_BASE_URL`. When unconfigured, the assistant executes verified database queries and explicitly notifies the user that external LLM generation requires configuration.
- **SMTP Email**: Set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS=True`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL`.
- **WhatsApp Business Cloud API**: Set `WHATSAPP_PHONE_NUMBER_ID` and `WHATSAPP_ACCESS_TOKEN`.
- **Twilio SMS**: Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_FROM_NUMBER`.
- **Stripe & Razorpay**: Set `STRIPE_SECRET_KEY` / `STRIPE_PUBLISHABLE_KEY` or `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET`. Meridian never stores payment card credentials in the CRM database.
- **Google Calendar OAuth**: Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI`.

---

## 9. Production Deployment (Docker Compose)

1. Copy `backend/.env.example` to `backend/.env` and set production values:
   - `DJANGO_DEBUG=False`
   - Strong random `DJANGO_SECRET_KEY` and `CRM_ENCRYPTION_KEY`
   - `DJANGO_ALLOWED_HOSTS=crm.yourdomain.com`
   - `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`
   - `DB_ENGINE=postgresql`, strong `POSTGRES_PASSWORD`
2. Launch the full stack (PostgreSQL 16, Redis 7, Daphne ASGI, Celery Worker, Celery Beat):
   ```bash
   docker compose up -d --build
   ```
3. Place Nginx or Caddy in front of port `8000` for TLS/HTTPS termination and WebSocket (`Upgrade`/`Connection`) proxying.
