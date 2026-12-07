from rest_framework.permissions import BasePermission

from apps.billing.services.entitlements import (
    ensure_module_entitlement,
    SubscriptionRequiredError,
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

        installation = CompanyModule.objects.filter(
            company=company,
            module_key=module_key,
            status=CompanyModule.Status.INSTALLED,
            is_enabled=True,
        ).first()

        if installation is None:
            return False

        # Match installation/enablement and module-list entitlement checks.
        # A catalog price change must not revoke a preserved free entitlement
        # or remove the subscription requirement from a paid installation.
        try:
            ensure_module_entitlement(company, module, installation)
        except SubscriptionRequiredError:
            return False
        return True
