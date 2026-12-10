from rest_framework.permissions import BasePermission

CRM_MODULES = [
    "dashboard",
    "companies",
    "branches",
    "users",
    "leads",
    "customers",
    "contacts",
    "deals",
    "pipelines",
    "tasks",
    "calendar",
    "communications",
    "marketing",
    "tickets",
    "reports",
    "employees",
    "invoices",
    "payments",
    "documents",
    "notifications",
    "automations",
    "ai",
    "settings",
    "integrations",
    "audit_logs",
]

CRM_ACTIONS = ["view", "create", "edit", "delete", "export", "manage"]

ALL_PERMISSIONS = [f"{m}.{a}" for m in CRM_MODULES for a in CRM_ACTIONS]
VIEW_ONLY_PERMISSIONS = [f"{m}.view" for m in CRM_MODULES if m not in ("audit_logs", "integrations")]

ROLE_DEFAULT_PERMISSIONS = {
    "super_admin": ALL_PERMISSIONS,
    "company_admin": [p for p in ALL_PERMISSIONS if p != "companies.delete"],
    "branch_manager": [
        "dashboard.view", "branches.view", "branches.edit", "users.view", "users.create", "users.edit",
        "leads.view", "leads.create", "leads.edit", "leads.delete", "leads.export", "leads.manage",
        "customers.view", "customers.create", "customers.edit", "customers.delete", "customers.export",
        "contacts.view", "contacts.create", "contacts.edit", "contacts.delete", "contacts.export",
        "deals.view", "deals.create", "deals.edit", "deals.delete", "deals.export", "deals.manage",
        "pipelines.view", "tasks.view", "tasks.create", "tasks.edit", "tasks.delete",
        "calendar.view", "calendar.create", "calendar.edit", "calendar.delete",
        "communications.view", "communications.create", "communications.edit",
        "marketing.view", "marketing.create", "marketing.edit",
        "tickets.view", "tickets.create", "tickets.edit", "tickets.manage",
        "reports.view", "reports.create", "reports.export",
        "employees.view", "employees.create", "employees.edit",
        "invoices.view", "invoices.create", "invoices.edit", "invoices.export",
        "payments.view", "payments.create",
        "documents.view", "documents.create", "documents.edit", "documents.delete",
        "notifications.view", "notifications.manage",
        "automations.view", "automations.create", "automations.edit",
        "ai.view", "ai.create", "settings.view",
    ],
    "sales_manager": [
        "dashboard.view", "users.view",
        "leads.view", "leads.create", "leads.edit", "leads.delete", "leads.export", "leads.manage",
        "customers.view", "customers.create", "customers.edit", "customers.export",
        "contacts.view", "contacts.create", "contacts.edit", "contacts.delete", "contacts.export",
        "deals.view", "deals.create", "deals.edit", "deals.delete", "deals.export", "deals.manage",
        "pipelines.view", "pipelines.create", "pipelines.edit", "pipelines.manage",
        "tasks.view", "tasks.create", "tasks.edit", "tasks.delete",
        "calendar.view", "calendar.create", "calendar.edit", "calendar.delete",
        "communications.view", "communications.create", "communications.edit",
        "marketing.view", "tickets.view",
        "reports.view", "reports.create", "reports.export",
        "employees.view", "invoices.view", "invoices.create",
        "documents.view", "documents.create", "documents.edit",
        "notifications.view", "automations.view", "automations.create", "automations.edit",
        "ai.view", "ai.create", "settings.view",
    ],
    "sales_executive": [
        "dashboard.view",
        "leads.view", "leads.create", "leads.edit",
        "customers.view", "customers.create", "customers.edit",
        "contacts.view", "contacts.create", "contacts.edit",
        "deals.view", "deals.create", "deals.edit",
        "pipelines.view",
        "tasks.view", "tasks.create", "tasks.edit",
        "calendar.view", "calendar.create", "calendar.edit",
        "communications.view", "communications.create",
        "tickets.view", "tickets.create",
        "invoices.view", "invoices.create",
        "documents.view", "documents.create",
        "notifications.view", "reports.view",
        "ai.view", "ai.create", "settings.view",
    ],
    "marketing_manager": [
        "dashboard.view",
        "leads.view", "leads.create", "leads.edit", "leads.export",
        "customers.view", "customers.export",
        "contacts.view", "contacts.create", "contacts.edit", "contacts.export",
        "marketing.view", "marketing.create", "marketing.edit", "marketing.delete", "marketing.export", "marketing.manage",
        "communications.view", "communications.create", "communications.edit",
        "tasks.view", "tasks.create", "tasks.edit",
        "calendar.view", "calendar.create", "calendar.edit",
        "documents.view", "documents.create",
        "reports.view", "reports.create", "reports.export",
        "notifications.view", "automations.view", "automations.create", "automations.edit",
        "ai.view", "ai.create", "settings.view",
    ],
    "support_agent": [
        "dashboard.view",
        "customers.view", "contacts.view", "contacts.create", "contacts.edit",
        "tickets.view", "tickets.create", "tickets.edit", "tickets.manage",
        "tasks.view", "tasks.create", "tasks.edit",
        "calendar.view", "calendar.create", "calendar.edit",
        "communications.view", "communications.create",
        "documents.view", "documents.create",
        "notifications.view", "reports.view",
        "ai.view", "ai.create", "settings.view",
    ],
    "finance_manager": [
        "dashboard.view",
        "customers.view", "contacts.view", "deals.view",
        "invoices.view", "invoices.create", "invoices.edit", "invoices.delete", "invoices.export", "invoices.manage",
        "payments.view", "payments.create", "payments.edit", "payments.delete", "payments.export", "payments.manage",
        "reports.view", "reports.create", "reports.export",
        "documents.view", "documents.create", "documents.edit",
        "tasks.view", "tasks.create", "tasks.edit",
        "calendar.view", "communications.view", "communications.create",
        "notifications.view", "ai.view", "ai.create", "settings.view",
    ],
    "employee": [
        "dashboard.view",
        "leads.view", "customers.view", "contacts.view", "deals.view", "pipelines.view",
        "tasks.view", "tasks.create", "tasks.edit",
        "calendar.view", "calendar.create", "calendar.edit",
        "communications.view", "communications.create",
        "tickets.view", "tickets.create",
        "documents.view", "documents.create",
        "notifications.view", "employees.view",
        "ai.view", "settings.view",
    ],
    "read_only": VIEW_ONLY_PERMISSIONS,
}


METHOD_ACTION_MAP = {
    "GET": "view",
    "HEAD": "view",
    "OPTIONS": "view",
    "POST": "create",
    "PUT": "edit",
    "PATCH": "edit",
    "DELETE": "delete",
}


def user_has_permission(user, module: str, action: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or getattr(user, "role_slug", None) == "super_admin":
        return True
    perms = user.get_effective_permissions()
    return f"{module}.{action}" in perms or f"{module}.manage" in perms


class HasModulePermission(BasePermission):
    """
    Granular RBAC permission class enforced on the backend for every ViewSet/APIView.
    Views set `permission_module = '<module>'` and optionally `action_permission_map = {...}`.
    """

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or getattr(user, "role_slug", None) == "super_admin":
            return True

        module = getattr(view, "permission_module", None)
        if not module:
            return True

        action_name = getattr(view, "action", None)
        custom_map = getattr(view, "action_permission_map", {})
        if action_name and action_name in custom_map:
            required_action = custom_map[action_name]
        else:
            required_action = METHOD_ACTION_MAP.get(request.method, "view")

        return user_has_permission(user, module, required_action)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_superuser or getattr(user, "role_slug", None) == "super_admin":
            return True

        # Strict tenant isolation check
        obj_company_id = getattr(obj, "company_id", None)
        if obj_company_id is not None and obj_company_id != user.company_id:
            return False

        # Branch-level enforcement for branch-restricted users
        if getattr(user, "is_branch_restricted", False) and user.branch_id:
            obj_branch_id = getattr(obj, "branch_id", None)
            if obj_branch_id is not None and obj_branch_id != user.branch_id:
                return False

        return self.has_permission(request, view)


class IsCompanyAdminOrSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return user.is_superuser or getattr(user, "role_slug", "") in (
            "super_admin",
            "company_admin",
        )
