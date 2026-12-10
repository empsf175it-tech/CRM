# Meridian CRM — Enterprise System Architecture

## 1. Multi-Tenant & Security Architecture
- Every domain record inherits from `apps.core.models.TenantModel`, attaching `company`, `branch`, `created_by`, `updated_by`, UUID primary key, timestamps, and soft-delete fields (`is_deleted`, `deleted_at`, `deleted_by`).
- `TenantScopedMixin` filters every `ViewSet` queryset by the authenticated user's company (and branch if the user holds a branch-restricted role), preventing cross-tenant read, write, search, or AI leakage.
- `HasModulePermission` enforces granular `module.action` RBAC on every backend endpoint across all 10 built-in roles and custom company roles.
- Secrets for third-party integrations are encrypted at rest via `cryptography.fernet.Fernet` (`apps.core.encryption`), and API keys store only SHA-256 hashes (`apps.integrations.models.APIKey`).

## 2. Asynchronous & Real-Time Architecture
- **Django Channels + ASGI (`daphne`)**: Powers `/ws/notifications/` (real-time alert fan-out) and `/ws/chat/<room_id>/` (tenant-verified team chat). Uses `channels_redis` in production and `InMemoryChannelLayer` for local zero-dependency dev.
- **Celery + Redis**: Executes workflow automation actions (`execute_automation_task`) and scheduled Beat jobs (overdue tasks hourly, overdue invoices daily, upcoming meeting reminders every 15 minutes, inactive lead flagging daily).
- **Automation Safety**: Thread-local depth limiting (`MAX_AUTOMATION_DEPTH = 2`) prevents infinite recursive loops, and 60-second SHA-256 idempotency keys prevent duplicate executions.

## 3. Financial Integrity
- All monetary columns use `models.DecimalField` (`max_digits=14..16`, `decimal_places=2`).
- Invoice totals and payment status reconciliations run inside `@transaction.atomic` blocks.
- PDF invoices are rendered server-side via ReportLab (`apps.finance.pdf`).

## 4. AI Intelligence Separation
- `apps.ai_assistant.services` separates **Verified Database Queries** (live ORM aggregations strictly bounded by `user_has_permission` and `user.company`) from **External LLM Completions** (OpenAI, Gemini, Anthropic, Ollama).
- Unconfigured providers always return `ai_configured: false` and explicit setup instructions instead of simulated AI responses.
