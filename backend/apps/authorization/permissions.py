
from rest_framework.permissions import BasePermission

from apps.authorization.access import has_company_permission

class HasCompanyPermission(BasePermission):
    """
    Checks whether the user has a required permission
    within the currently selected company.

    The view can define either:
        required_permission = "users.view"

    Or:
        permission_codename = "users.view"
    """

    message = "You do not have the required company permission."

    permission_codename = None

    def has_permission(self, request, view):
        company = getattr(request, "company", None)

        if company is None:
            return False

        required_permission = (
            getattr(view, "required_permission", None)
            or getattr(view, "permission_codename", None)
            or self.permission_codename
        )

        if not isinstance(required_permission, str):
            return False

        if not required_permission.strip():
            return False

        return has_company_permission(
            user=request.user,
            company=company,
            permission=required_permission,
        )

class CanManageCompanyRoles(BasePermission):
    """
    Enforce company-level role management permissions.
    """

    message = "You do not have permission to manage company roles."

    permission_map = {
        "GET": {"roles.view"},
        "HEAD": {"roles.view"},
        "POST": {"roles.create"},
        "PATCH": {"roles.update"},
        "PUT": {"roles.update"},
        "DELETE": {"roles.delete"},
    }

    def has_permission(self, request, view):
        company = getattr(request, "company", None)

        if company is None:
            return False

        if request.method == "OPTIONS":
            return True

        required_permissions = self.permission_map.get(
            request.method
        )

        if required_permissions is None:
            return False

        return all(
            has_company_permission(
                user=request.user,
                company=company,
                permission=permission,
            )
            for permission in required_permissions
        )
