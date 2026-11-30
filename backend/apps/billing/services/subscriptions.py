
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.billing.models import (
    CompanyModuleSubscription,
    ModuleSubscriptionPrice,
)
from apps.plugin_manager.models import ModuleCatalog


class SubscriptionError(Exception):
    """Raised when a subscription operation is invalid."""


def _get_subscription_price(module, billing_cycle):
    price = ModuleSubscriptionPrice.objects.filter(
        module=module,
    ).first()

    if price is None:
        raise SubscriptionError(
            f"Pricing is not configured for {module.name}."
        )

    if billing_cycle == CompanyModuleSubscription.BillingCycle.MONTHLY:
        return price.monthly_price, price.currency

    if billing_cycle == CompanyModuleSubscription.BillingCycle.YEARLY:
        return price.yearly_price, price.currency

    raise SubscriptionError("Invalid billing cycle.")


@transaction.atomic
def create_pending_subscription(
    company,
    module_key,
    billing_cycle,
    user=None,
):
    """
    Create a pending subscription using trusted backend pricing.

    Does not activate or install the module.
    """

    module = (
        ModuleCatalog.objects
        .select_for_update()
        .filter(
            key=module_key,
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True,
        )
        .first()
    )

    if module is None:
        raise SubscriptionError(
            "This module is currently unavailable for subscription."
        )

    existing_active = (
        CompanyModuleSubscription.objects
        .filter(
            company=company,
            module=module,
            status=CompanyModuleSubscription.Status.ACTIVE,
        )
        .exists()
    )

    if existing_active:
        raise SubscriptionError(
            "Your company already has an active subscription for this module."
        )

    amount, currency = _get_subscription_price(
        module,
        billing_cycle,
    )

    return CompanyModuleSubscription.objects.create(
        company=company,
        module=module,
        billing_cycle=billing_cycle,
        price_amount=amount,
        currency=currency,
        status=CompanyModuleSubscription.Status.PENDING,
        created_by=user,
    )


@transaction.atomic
def activate_subscription(subscription):
    """
    Activate a subscription after trusted payment verification.

    IMPORTANT:
    Only call this service from a verified payment workflow.
    Never call it directly from a frontend success redirect.
    """

    subscription = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .get(pk=subscription.pk)
    )

    if subscription.status == CompanyModuleSubscription.Status.ACTIVE:
        return subscription

    if subscription.status != CompanyModuleSubscription.Status.PENDING:
        raise SubscriptionError(
            "Only pending subscriptions can be activated."
        )

    another_active = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .filter(
            company=subscription.company,
            module=subscription.module,
            status=CompanyModuleSubscription.Status.ACTIVE,
        )
        .exclude(pk=subscription.pk)
        .exists()
    )

    if another_active:
        raise SubscriptionError(
            "An active subscription already exists for this module."
        )

    now = timezone.now()

    if subscription.billing_cycle == CompanyModuleSubscription.BillingCycle.MONTHLY:
        expires_at = now + timedelta(days=30)

    elif subscription.billing_cycle == CompanyModuleSubscription.BillingCycle.YEARLY:
        expires_at = now + timedelta(days=365)

    else:
        raise SubscriptionError("Invalid billing cycle.")

    subscription.status = CompanyModuleSubscription.Status.ACTIVE
    subscription.starts_at = now
    subscription.expires_at = expires_at

    subscription.save(
        update_fields=[
            "status",
            "starts_at",
            "expires_at",
            "updated_at",
        ]
    )

    return subscription


@transaction.atomic
def cancel_subscription(subscription):
    """
    Cancel a subscription.

    Cancellation prevents renewal. This implementation does not
    automatically revoke access before the paid period expires.
    """

    subscription = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .get(pk=subscription.pk)
    )

    if subscription.status == CompanyModuleSubscription.Status.CANCELLED:
        return subscription

    if subscription.status not in {
        CompanyModuleSubscription.Status.ACTIVE,
        CompanyModuleSubscription.Status.PENDING,
    }:
        raise SubscriptionError(
            "This subscription cannot be cancelled."
        )

    subscription.status = CompanyModuleSubscription.Status.CANCELLED
    subscription.cancelled_at = timezone.now()

    subscription.save(
        update_fields=[
            "status",
            "cancelled_at",
            "updated_at",
        ]
    )

    return subscription


def get_company_subscriptions(company):
    """Return subscription history for a company."""

    return (
        CompanyModuleSubscription.objects
        .filter(company=company)
        .select_related("module")
        .prefetch_related("payments")
        .order_by("-created_at")
    )
