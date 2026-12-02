from django.utils import timezone

from apps.billing.models import CompanyModuleSubscription


class SubscriptionRequiredError(Exception):
    """Raised when a paid module has no valid subscription."""


class SubscriptionConfigurationError(Exception):
    """Raised when a paid module has incomplete billing configuration."""


def module_requires_subscription(module):
    """
    Determine whether a module requires a subscription.

    This is an explicit module configuration, not a price-based inference.
    """
    return module.requires_subscription


def has_active_subscription(company, module):
    """Check whether the company has a currently valid subscription."""

    now = timezone.now()

    return CompanyModuleSubscription.objects.filter(
        company=company,
        module=module,
        status=CompanyModuleSubscription.Status.ACTIVE,
        starts_at__lte=now,
        expires_at__gt=now,
    ).exists()


def ensure_module_entitlement(company, module):
    """Allow free modules or require a valid subscription for paid modules."""

    if not module_requires_subscription(module):
        return

    if not has_active_subscription(company, module):
        raise SubscriptionRequiredError(
            f"An active subscription is required to use {module.name}."
        )