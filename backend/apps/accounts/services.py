from apps.accounts.models import CRMPermission, Role
from apps.core.permissions import CRM_ACTIONS, CRM_MODULES, ROLE_DEFAULT_PERMISSIONS


def ensure_system_permissions_and_roles():
    """Idempotently seed all granular CRM permissions and the 10 system roles."""
    perm_objs = {}
    for module in CRM_MODULES:
        for action in CRM_ACTIONS:
            code = f"{module}.{action}"
            perm, _ = CRMPermission.objects.get_or_create(
                code=code,
                defaults={
                    "module": module,
                    "action": action,
                    "description": f"Can {action} {module.replace('_', ' ')}",
                },
            )
            perm_objs[code] = perm

    roles = {}
    for slug, name in Role.SYSTEM_ROLES:
        role, created = Role.objects.get_or_create(
            company=None,
            slug=slug,
            defaults={
                "name": name,
                "description": f"Built-in {name} role",
                "is_system": True,
                "is_branch_scoped": slug == "branch_manager",
            },
        )
        if created or role.permissions.count() == 0:
            codes = ROLE_DEFAULT_PERMISSIONS.get(slug, [])
            role.permissions.set([perm_objs[c] for c in codes if c in perm_objs])
        roles[slug] = role
    return roles
