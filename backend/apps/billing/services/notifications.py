from apps.billing.models import SubscriptionNotification


def record_subscription_notification(subscription, event_type, dedupe_key, payload=None):
    """Record a once-only lifecycle notification event for a dispatcher."""
    notification, _ = SubscriptionNotification.objects.get_or_create(
        dedupe_key=dedupe_key,
        defaults={
            "subscription": subscription,
            "event_type": event_type,
            "payload": payload or {},
        },
    )
    return notification
