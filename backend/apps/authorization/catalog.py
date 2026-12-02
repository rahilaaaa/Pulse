"""Canonical permission catalog and presentation metadata.

Permission categories are presentation metadata only. Authorization decisions
continue to use permission codenames.
"""


CORE_PERMISSION_CATEGORIES = {
    "dashboard": {"label": "Dashboard", "order": 10},
    "company": {"label": "Company", "order": 20},
    "users": {"label": "Users & Memberships", "order": 30},
    "invitations": {"label": "Invitations", "order": 40},
    "roles": {"label": "Roles & Permissions", "order": 50},
    "modules": {"label": "Modules", "order": 60},
    "billing": {"label": "Billing", "order": 70},
    "dashboards": {"label": "Dashboards", "order": 80},
    "audit": {"label": "Audit", "order": 90},
    "custom_entities": {"label": "Custom Entities", "order": 100},
}

# Core permission categories are explicit so category metadata cannot grant
# access and so similarly named permissions do not get grouped accidentally.
CORE_PERMISSION_CATEGORY_BY_CODENAME = {
    "dashboard.view": "dashboard",
    "company.view": "company",
    "company.update": "company",
    "company.settings.view": "company",
    "company.settings.update": "company",
    "company.logo.update": "company",
    "membership.view": "users",
    "membership.invite": "invitations",
    "membership.update": "users",
    "membership.remove": "users",
    "people.view": "users",
    "people.create": "users",
    "people.update": "users",
    "people.deactivate": "users",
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
    "roles.manage": "roles",
    "roles.create": "roles",
    "roles.update": "roles",
    "roles.delete": "roles",
    "roles.assign": "roles",
    "roles.permissions.view": "roles",
    "roles.permissions.update": "roles",
    "modules.view": "modules",
    "modules.install": "modules",
    "modules.configure": "modules",
    "modules.uninstall": "modules",
    "billing.view": "billing",
    "billing.manage": "billing",
    "dashboards.view": "dashboards",
    "dashboards.manage": "dashboards",
    "audit.view": "audit",
    "custom_entities.view": "custom_entities",
    "custom_entities.manage": "custom_entities",
    "custom_entities.create": "custom_entities",
    "custom_entities.update": "custom_entities",
    "custom_entities.delete": "custom_entities",
}


COMPANY_PERMISSIONS = [
    ("company.view", "Read the company and workspace bootstrap.", None),
    ("company.update", "Update the company display name and timezone.", None),
    ("membership.view", "List company memberships.", None),
    ("membership.invite", "Create, resend, and revoke invitations.", None),
    ("membership.update", "Suspend or reactivate a membership.", None),
    ("membership.remove", "Remove a membership.", None),
    ("people.view", "List people in the company.", None),
    ("people.create", "Create a person.", None),
    ("people.update", "Update a person.", None),
    ("people.deactivate", "Set a person inactive.", None),
    ("departments.view", "List departments.", None),
    ("departments.manage", "Create and update departments.", None),
    ("roles.view", "List roles and their permissions.", None),
    ("roles.manage", "Create roles, edit permissions, and assign roles.", None),
    ("modules.view", "View the module catalog and installation state.", None),
    ("modules.install", "Install and retry a module.", None),
    ("modules.configure", "Update module installation config.", None),
    ("modules.uninstall", "Mark a module uninstalled without deleting its business rows.", None),
    ("billing.view", "View the company subscription.", None),
    ("billing.manage", "Update the company billing profile.", None),
    ("dashboards.view", "View the dashboard assigned to the caller.", None),
    ("dashboards.manage", "Edit and publish role dashboards.", None),
    ("audit.view", "Read the company audit log.", None),
    ("custom_entities.manage", "Create and archive custom entities and their fields.", None),
    ("custom_entities.view", "List and view custom entity records.", None),
    ("custom_entities.create", "Create custom entity records.", None),
    ("custom_entities.update", "Update custom entity records.", None),
    ("custom_entities.delete", "Archive custom entity records.", None),
    ("hrms.leave.view", "Read leave policies and requests.", "hrms"),
    ("hrms.leave.request", "Create a leave request for the caller's person.", "hrms"),
    ("hrms.leave.decide", "Approve or reject leave requests.", "hrms"),
    ("hrms.activation.view", "View HRMS setup and feature readiness.", "hrms"),
    ("hrms.activation.manage", "Configure and activate HRMS features.", "hrms"),
    ("hrms.employee.view", "View authorized employee records.", "hrms"),
    ("hrms.employee.manage", "Create and update HRMS employment records.", "hrms"),
    ("hrms.location.manage", "Manage HRMS work locations.", "hrms"),
    ("hrms.reporting.manage", "Manage employment reporting relationships.", "hrms"),
    ("hrms.attendance.view", "View authorized attendance records.", "hrms"),
    ("hrms.attendance.check_in", "Record the caller's attendance check-in.", "hrms"),
    ("hrms.attendance.check_out", "Record the caller's attendance check-out.", "hrms"),
    ("hrms.attendance.manage", "Manage company attendance schedules and records.", "hrms"),
    ("hrms.attendance.correction.approve", "Approve in-scope attendance corrections.", "hrms"),
    ("hrms.documents.view", "View authorized employee documents.", "hrms"),
    ("hrms.documents.manage", "Manage employee document records.", "hrms"),
    ("hrms.compensation.view", "View authorized compensation information.", "hrms"),
    ("hrms.compensation.own.view", "View the caller's own compensation information.", "hrms"),
    ("hrms.compensation.manage", "Manage employee compensation.", "hrms"),
    ("hrms.payroll.view", "View authorized payroll data.", "hrms"),
    ("hrms.payroll.calculate", "Calculate payroll runs.", "hrms"),
    ("hrms.payroll.approve", "Approve submitted payroll runs.", "hrms"),
    ("hrms.payroll.finalize", "Finalize approved payroll runs.", "hrms"),
    ("hrms.payroll.reverse", "Reverse finalized payroll runs.", "hrms"),
    ("hrms.payroll.payment_status", "Record payroll payment status.", "hrms"),
    ("hrms.payroll.payslip.view", "View authorized payslips.", "hrms"),
    ("hrms.payroll.payslip.own", "View the caller's own finalized payslips.", "hrms"),
    ("hrms.documents.sensitive.view", "View sensitive identity documents.", "hrms"),
    ("hrms.attendance.evidence.view", "View sensitive attendance verification evidence.", "hrms"),
    ("parties.view", "View external parties.", None),
    ("parties.manage", "Create and update external parties.", None),
    ("projects.view", "View projects and tasks.", "projects"),
    ("projects.manage", "Create and update projects and tasks.", "projects"),
    ("crm.view", "View CRM leads and accounts.", "crm"),
    ("crm.manage", "Create and convert CRM leads and accounts.", "crm"),
    ("commerce.view", "View commerce products and orders.", "commerce"),
    ("commerce.manage", "Create commerce products and orders.", "commerce"),
]

OWNER_FLOOR = ("company.update", "roles.manage", "billing.manage", "membership.invite", "custom_entities.manage")

RESTRICTED_COMPANY_PERMISSION_CODES = frozenset(
    {
        "hrms.compensation.view",
        "hrms.compensation.manage",
        "hrms.payroll.view",
        "hrms.payroll.calculate",
        "hrms.payroll.approve",
        "hrms.payroll.finalize",
        "hrms.payroll.reverse",
        "hrms.payroll.payment_status",
        "hrms.payroll.payslip.view",
        "hrms.documents.sensitive.view",
        "hrms.attendance.evidence.view",
    }
)

HR_MANAGER = (
    "company.view",
    "membership.view",
    "membership.invite",
    "people.view",
    "people.create",
    "people.update",
    "people.deactivate",
    "departments.view",
    "departments.manage",
    "hrms.leave.view",
    "hrms.leave.request",
    "hrms.leave.decide",
    "hrms.activation.view",
    "hrms.activation.manage",
    "hrms.employee.view",
    "hrms.employee.manage",
    "hrms.location.manage",
    "hrms.reporting.manage",
    "hrms.attendance.view",
    "hrms.attendance.manage",
    "hrms.attendance.correction.approve",
    "hrms.documents.view",
    "hrms.documents.manage",
    "dashboards.view",
)
DEPARTMENT_MANAGER = (
    "company.view",
    "people.view",
    "people.update",
    "departments.view",
    "hrms.leave.view",
    "hrms.leave.decide",
    "hrms.employee.view",
    "hrms.attendance.view",
    "hrms.attendance.correction.approve",
    "dashboards.view",
)
EMPLOYEE = (
    "company.view",
    "people.view",
    "dashboards.view",
    "hrms.leave.view",
    "hrms.leave.request",
    "hrms.attendance.check_in",
    "hrms.attendance.check_out",
    "hrms.compensation.own.view",
    "hrms.payroll.payslip.own",
)

ROLE_TEMPLATES = [
    ("owner", "Owner", "Every company permission. This role cannot be removed while it is the last owner.", True, None),
    ("administrator", "Administrator", "Every company permission. This role is not the protected owner.", False, None),
    ("hr_manager", "HR Manager", "People, invitations, and leave decisions.", False, HR_MANAGER),
    ("department_manager", "Department Manager", "People in view and leave decisions.", False, DEPARTMENT_MANAGER),
    ("employee", "Employee", "Workspace view and the caller's own leave requests.", False, EMPLOYEE),
]

NAV_CATALOG = [
    ("dashboard", "Dashboard", "company.view", None),
    ("users", "User Management", "membership.view", None),
    ("organization", "Organization", "departments.view", None),
    ("roles", "Roles & Permissions", "roles.view", None),
    ("studio", "Dashboard Studio", "dashboards.manage", None),
    ("modules", "Module Management", "modules.view", None),
    ("settings", "Company Settings", "company.update", None),
    ("custom-entities", "Custom Records", "custom_entities.view", None),
    ("audit", "Audit Logs", "audit.view", None),
    ("hrms", "HRMS", "hrms.leave.view", "hrms"),
    ("parties", "Parties", "parties.view", None),
    ("projects", "Projects", "projects.view", "projects"),
    ("crm", "CRM", "crm.view", "crm"),
    ("commerce", "Commerce", "commerce.view", "commerce"),
]

PLATFORM_PERMISSIONS = [
    ("platform.companies.view", "View companies, lifecycle, and usage summaries."),
    ("platform.companies.manage", "Suspend, reactivate, and close companies."),
    ("platform.users.view", "View global user and membership metrics."),
    ("platform.users.manage", "Create and update platform users and permission grants."),
    ("platform.billing.view", "View subscriptions, invoices, payments, refunds, and revenue."),
    ("platform.billing.manage", "Execute refunds."),
    ("platform.modules.manage", "View module adoption and manage the catalog."),
    ("platform.operations.view", "View failed webhooks, failed tasks, and health."),
    ("platform.audit.view", "View platform audit logs."),
]


def get_permission_category(permission):
    """Return presentation category without affecting authorization."""
    if permission.source == "core" and permission.module_key == "core":
        return CORE_PERMISSION_CATEGORY_BY_CODENAME.get(
            permission.codename,
            "other",
        )
    return permission.module_key


def get_permission_category_label(permission):
    """Return the display label for a permission's presentation category."""
    category = get_permission_category(permission)
    return CORE_PERMISSION_CATEGORIES.get(
        category,
        {"label": category.replace("_", " ").title()},
    )["label"]
