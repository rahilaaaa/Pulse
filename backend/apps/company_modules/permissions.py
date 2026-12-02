from rest_framework.permissions import BasePermission

from apps.billing.services.entitlements import (
    has_active_subscription,
    module_requires_subscription,
)
from apps.plugin_manager.models import ModuleCatalog

from .models import CompanyModule


class HasInstalledModule(BasePermission):
    """
    Allow access only when the module is installed, enabled,
    globally available, and properly subscribed if required.

    The view must define its module_key attribute.
    """

    message = (
        "This module is unavailable, not enabled for your company, "
        "or its subscription is inactive or expired."
    )

    def has_permission(self, request, view):
        company = getattr(request, "company", None)
        module_key = getattr(view, "module_key", None)

        if company is None or not module_key:
            return False

        module = ModuleCatalog.objects.filter(
            key=module_key,
            is_registered=True,
            status=ModuleCatalog.Status.AVAILABLE,
        ).first()

        if module is None:
            return False

        is_enabled = CompanyModule.objects.filter(
            company=company,
            module_key=module_key,
            status=CompanyModule.Status.INSTALLED,
            is_enabled=True,
        ).exists()

        if not is_enabled:
            return False

        if not module_requires_subscription(module):
            return True

        return has_active_subscription(company, module)