from django.db import transaction

from apps.billing.models import ModuleSubscriptionPrice
from apps.plugin_manager.models import ModuleCatalog


def get_module_subscription_pricing():
    modules = (
        ModuleCatalog.objects
        .select_related("subscription_price")
        .order_by("name")
    )

    results = []

    for module in modules:
        price = getattr(module, "subscription_price", None)

        results.append({
            "module_key": module.key,
            "module_name": module.name,
            "module_status": module.status,
            "requires_subscription": module.requires_subscription,
            "monthly_price": price.monthly_price if price else None,
            "yearly_price": price.yearly_price if price else None,
            "currency": price.currency if price else "INR",
        })

    return results


@transaction.atomic
def update_module_subscription_pricing(
    module_key,
    requires_subscription,
    monthly_price,
    yearly_price,
    user=None,
):
    module = (
        ModuleCatalog.objects
        .select_for_update()
        .filter(key=module_key)
        .first()
    )

    if module is None:
        raise ModuleCatalog.DoesNotExist("Module not found.")

    module.requires_subscription = requires_subscription
    module.save(update_fields=["requires_subscription", "updated_at"])

    price, _ = ModuleSubscriptionPrice.objects.update_or_create(
        module=module,
        defaults={
            "monthly_price": monthly_price,
            "yearly_price": yearly_price,
            "currency": ModuleSubscriptionPrice.Currency.INR,
        },
    )

    return price