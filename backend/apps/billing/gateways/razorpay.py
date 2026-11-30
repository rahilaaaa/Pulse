
from decimal import Decimal

import razorpay
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class RazorpayGateway:
    """Adapter for Razorpay payment operations."""

    def __init__(self):
        key_id = getattr(settings, "RAZORPAY_KEY_ID", "")
        key_secret = getattr(settings, "RAZORPAY_KEY_SECRET", "")

        if not key_id or not key_secret:
            raise ImproperlyConfigured(
                "Razorpay API credentials are not configured."
            )

        self.key_id = key_id
        self.client = razorpay.Client(
            auth=(key_id, key_secret)
        )

    @staticmethod
    def to_paise(amount):
        """Convert INR Decimal amount to integer paise."""

        amount = Decimal(str(amount))

        if amount < 0:
            raise ValueError("Payment amount cannot be negative.")

        paise = amount * 100

        if paise != paise.to_integral_value():
            raise ValueError(
                "Payment amount cannot have more than two decimal places."
            )

        return int(paise)

    def create_order(self, payment):
        """Create a Razorpay order for an existing pending payment."""

        amount_paise = self.to_paise(payment.amount)

        if amount_paise <= 0:
            raise ValueError("Payment amount must be greater than zero.")

        if payment.currency != "INR":
            raise ValueError("Only INR payments are currently supported.")

        return self.client.order.create({
            "amount": amount_paise,
            "currency": payment.currency,
            "receipt": str(payment.reference),
            "notes": {
                "payment_reference": str(payment.reference),
                "subscription_id": str(payment.subscription_id),
            },
        })

    def verify_payment_signature(
        self,
        order_id,
        payment_id,
        signature,
    ):
        """Verify Razorpay Checkout's payment signature."""

        self.client.utility.verify_payment_signature({
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature,
        })

    def verify_webhook_signature(self, raw_body, signature):
        """Verify the webhook using the original raw request body."""

        webhook_secret = getattr(
            settings,
            "RAZORPAY_WEBHOOK_SECRET",
            "",
        )

        if not webhook_secret:
            raise ImproperlyConfigured(
                "Razorpay webhook secret is not configured."
            )

        self.client.utility.verify_webhook_signature(
            raw_body.decode("utf-8"),
            signature,
            webhook_secret,
        )
