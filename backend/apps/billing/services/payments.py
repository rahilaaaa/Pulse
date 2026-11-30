
from django.db import transaction
from django.utils import timezone

from apps.billing.gateways.razorpay import RazorpayGateway
from apps.billing.models import (
    CompanyModuleSubscription,
    SubscriptionPayment,
)
from apps.billing.services.subscriptions import (
    SubscriptionError,
    activate_subscription,
)


class PaymentError(Exception):
    """Raised when a payment operation fails."""


@transaction.atomic
def create_payment_order(subscription_id):
    """
    Create a Razorpay order for a pending subscription.

    The amount always comes from the backend subscription record.
    """

    subscription = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .get(pk=subscription_id)
    )

    if subscription.status != CompanyModuleSubscription.Status.PENDING:
        raise PaymentError(
            "Only pending subscriptions can receive payments."
        )

    if subscription.currency != "INR":
        raise PaymentError("Only INR payments are supported.")

    # Reuse an existing Razorpay order when one has already been created.
    payment = (
        SubscriptionPayment.objects
        .select_for_update()
        .filter(
            subscription=subscription,
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
            gateway_order_id__isnull=False,
        )
        .first()
    )

    if payment:
        return payment

    # Reuse an incomplete pending payment record if possible.
    payment = (
        SubscriptionPayment.objects
        .select_for_update()
        .filter(
            subscription=subscription,
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
            gateway_order_id__isnull=True,
        )
        .first()
    )

    if payment is None:
        payment = SubscriptionPayment.objects.create(
            subscription=subscription,
            amount=subscription.price_amount,
            currency=subscription.currency,
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
        )

    if payment.amount != subscription.price_amount:
        raise PaymentError("Payment amount does not match subscription price.")

    gateway = RazorpayGateway()

    try:
        order = gateway.create_order(payment)
    except Exception as exc:
        raise PaymentError(
            "Unable to create the Razorpay payment order."
        ) from exc

    order_id = order.get("id")

    if not order_id:
        raise PaymentError("Razorpay did not return an order ID.")

    if (
        order.get("amount") != gateway.to_paise(payment.amount)
        or order.get("currency") != payment.currency
    ):
        raise PaymentError("Razorpay order details do not match the payment.")

    payment.gateway_order_id = order_id
    payment.save(update_fields=["gateway_order_id", "updated_at"])

    return payment


@transaction.atomic
def verify_payment(
    payment_reference,
    order_id,
    payment_id,
    signature,
):
    """
    Verify Razorpay Checkout payment and activate the subscription.

    Call only from a backend endpoint receiving payment details.
    """

    payment = (
        SubscriptionPayment.objects
        .select_for_update()
        .select_related("subscription")
        .get(reference=payment_reference)
    )

    # Make repeated successful verification requests idempotent.
    if payment.status == SubscriptionPayment.Status.PAID:
        if (
            payment.gateway_order_id == order_id
            and payment.gateway_payment_id == payment_id
        ):
            return payment.subscription

        raise PaymentError(
            "This payment was already completed with different details."
        )

    if payment.status != SubscriptionPayment.Status.PENDING:
        raise PaymentError("This payment is not pending.")

    if payment.gateway != "razorpay":
        raise PaymentError("Unexpected payment gateway.")

    if not payment.gateway_order_id:
        raise PaymentError("No Razorpay order exists for this payment.")

    if payment.gateway_order_id != order_id:
        raise PaymentError("Payment order ID does not match.")

    gateway = RazorpayGateway()

    try:
        gateway.verify_payment_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature,
        )
    except Exception as exc:
        raise PaymentError("Razorpay payment signature is invalid.") from exc

    payment.status = SubscriptionPayment.Status.PAID
    payment.gateway_payment_id = payment_id
    payment.paid_at = timezone.now()

    payment.save(
        update_fields=[
            "status",
            "gateway_payment_id",
            "paid_at",
            "updated_at",
        ]
    )

    try:
        subscription = activate_subscription(payment.subscription)
    except SubscriptionError as exc:
        # The enclosing transaction rolls back the PAID update too.
        raise PaymentError(
            "Payment was verified, but subscription activation failed."
        ) from exc

    return subscription
