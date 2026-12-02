
from django.urls import path

from apps.billing.views import (
    PlatformAdminModulePricingListView,
    PlatformAdminModulePricingUpdateView,
    CompanySubscriptionListCreateView,
    CreatePaymentOrderView,
    VerifyPaymentView,
    CancelSubscriptionView,
    RazorpayWebhookView,
)

app_name = "billing"

urlpatterns = [
    # Platform Admin: Pricing
    path(
        "pricing/",
        PlatformAdminModulePricingListView.as_view(),
        name="module-pricing-list",
    ),
    path(
        "pricing/<str:module_key>/",
        PlatformAdminModulePricingUpdateView.as_view(),
        name="module-pricing-update",
    ),

    # Company: Subscriptions
    path(
        "subscriptions/",
        CompanySubscriptionListCreateView.as_view(),
        name="company-subscriptions",
    ),
    path(
        "subscriptions/<int:subscription_id>/cancel/",
        CancelSubscriptionView.as_view(),
        name="cancel-subscription",
    ),

    # Company: Payments
    path(
        "payments/create-order/",
        CreatePaymentOrderView.as_view(),
        name="create-payment-order",
    ),
    path(
        "payments/verify/",
        VerifyPaymentView.as_view(),
        name="verify-payment",
    ),
    path(
        "webhook/",
        RazorpayWebhookView.as_view(),
        name="razorpay-webhook",
    ),
]
