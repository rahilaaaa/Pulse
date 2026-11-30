"""Canonical presentation metadata for the Pulse permission catalog.

Authorization decisions always use permission codenames. Categories are
metadata for grouping permissions in the UI and do not grant access.
"""

CORE_PERMISSION_CATEGORIES = {
    "dashboard": {"label": "Dashboard", "order": 10},
    "company": {"label": "Company", "order": 20},
    "users": {"label": "Users & Memberships", "order": 30},
    "invitations": {"label": "Invitations", "order": 40},
    "roles": {"label": "Roles & Permissions", "order": 50},
    "modules": {"label": "Modules", "order": 60},
}

# Only explicitly registered Core codenames receive a Core category. Plugin
# permissions fall back to their module key, keeping plugin ownership intact.
CORE_PERMISSION_CATEGORY_BY_CODENAME = {
    "dashboard.view": "dashboard",
    "company.view": "company",
    "company.update": "company",
    "company.settings.view": "company",
    "company.settings.update": "company",
    "company.logo.update": "company",
    "users.view": "users",
    "users.view_details": "users",
    "users.invite": "users",
    "users.update": "users",
    "users.deactivate": "users",
    "users.reactivate": "users",
    "users.remove": "users",
    "users.assign_roles": "users",
    "invitations.view": "invitations",
    "invitations.resend": "invitations",
    "invitations.revoke": "invitations",
    "roles.view": "roles",
    "roles.create": "roles",
    "roles.update": "roles",
    "roles.delete": "roles",
    "roles.assign": "roles",
    "roles.permissions.view": "roles",
    "roles.permissions.update": "roles",
    "modules.view": "modules",
    "modules.install": "modules",
    "modules.uninstall": "modules",
}


def get_permission_category(permission):
    if permission.source == "core" and permission.module_key == "core":
        return CORE_PERMISSION_CATEGORY_BY_CODENAME.get(
            permission.codename, "other"
        )
    return permission.module_key


def get_permission_category_label(permission):
    category = get_permission_category(permission)
    return CORE_PERMISSION_CATEGORIES.get(
        category, {"label": category.replace("_", " ").title()}
    )["label"]
