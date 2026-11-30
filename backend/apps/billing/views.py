
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.gateways.razorpay import RazorpayGateway
from apps.billing.models import (
    CompanyModuleSubscription,
    SubscriptionPayment,
)
from apps.billing.serializers import (
    CreatePaymentOrderSerializer,
    CreateSubscriptionSerializer,
    UpdateModuleSubscriptionPriceSerializer,
    VerifyPaymentSerializer,
)
from apps.billing.services.payments import (
    PaymentError,
    create_payment_order,
    verify_payment,
)
from apps.billing.services.pricing import (
    get_module_subscription_pricing,
    update_module_subscription_pricing,
)
from apps.billing.services.subscriptions import (
    SubscriptionError,
    cancel_subscription,
    create_pending_subscription,
    get_company_subscriptions,
)
from apps.memberships.models import CompanyMembership
from apps.memberships.permissions.company_access import HasActiveCompany
from apps.platform_admin.permissions import IsPlatformAdmin
from apps.plugin_manager.models import ModuleCatalog


def _require_billing_admin(request):
    """
    Only active company owners and admins can manage billing.
    """

    membership = CompanyMembership.objects.filter(
        company=request.company,
        user=request.user,
        status=CompanyMembership.Status.ACTIVE,
    ).first()

    if membership is None:
        raise PermissionDenied(
            "You do not have an active membership in this company."
        )

    if membership.role not in {
        CompanyMembership.Role.OWNER,
        CompanyMembership.Role.ADMIN,
    }:
        raise PermissionDenied(
            "Only company owners and admins can manage billing."
        )


# --------------------------------------------------
# Platform Admin: Module Pricing
# --------------------------------------------------

class PlatformAdminModulePricingListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        pricing = get_module_subscription_pricing()
        return Response(pricing)


class PlatformAdminModulePricingUpdateView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def put(self, request, module_key):
        serializer = UpdateModuleSubscriptionPriceSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        try:
            price = update_module_subscription_pricing(
                module_key=module_key,
                monthly_price=serializer.validated_data["monthly_price"],
                yearly_price=serializer.validated_data["yearly_price"],
                user=request.user,
            )
        except ModuleCatalog.DoesNotExist:
            return Response(
                {"detail": "Module not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            {
                "message": "Module pricing updated successfully.",
                "module_key": price.module.key,
                "module_name": price.module.name,
                "monthly_price": price.monthly_price,
                "yearly_price": price.yearly_price,
                "currency": price.currency,
            },
            status=status.HTTP_200_OK,
        )


# --------------------------------------------------
# Company: Subscriptions
# --------------------------------------------------

class CompanySubscriptionListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        _require_billing_admin(request)

        subscriptions = get_company_subscriptions(request.company)

        data = [
            {
                "id": subscription.id,
                "module_key": subscription.module.key,
                "module_name": subscription.module.name,
                "billing_cycle": subscription.billing_cycle,
                "price_amount": subscription.price_amount,
                "currency": subscription.currency,
                "status": subscription.status,
                "starts_at": subscription.starts_at,
                "expires_at": subscription.expires_at,
                "cancelled_at": subscription.cancelled_at,
                "created_at": subscription.created_at,
            }
            for subscription in subscriptions
        ]

        return Response(data)

    def post(self, request):
        _require_billing_admin(request)

        serializer = CreateSubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            subscription = create_pending_subscription(
                company=request.company,
                module_key=serializer.validated_data["module_key"],
                billing_cycle=serializer.validated_data["billing_cycle"],
                user=request.user,
            )
        except SubscriptionError as exc:
            raise ValidationError({"detail": str(exc)})

        return Response(
            {
                "message": "Pending subscription created.",
                "subscription": {
                    "id": subscription.id,
                    "module_key": subscription.module.key,
                    "module_name": subscription.module.name,
                    "billing_cycle": subscription.billing_cycle,
                    "price_amount": subscription.price_amount,
                    "currency": subscription.currency,
                    "status": subscription.status,
                },
            },
            status=status.HTTP_201_CREATED,
        )


# --------------------------------------------------
# Company: Create Razorpay Order
# --------------------------------------------------

class CreatePaymentOrderView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def post(self, request):
        _require_billing_admin(request)

        serializer = CreatePaymentOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        subscription = get_object_or_404(
            CompanyModuleSubscription,
            pk=serializer.validated_data["subscription_id"],
            company=request.company,
        )

        try:
            payment = create_payment_order(subscription.id)
        except PaymentError as exc:
            raise ValidationError({"detail": str(exc)})

        gateway = RazorpayGateway()

        return Response(
            {
                "payment_reference": str(payment.reference),
                "razorpay_order_id": payment.gateway_order_id,
                "amount": gateway.to_paise(payment.amount),
                "currency": payment.currency,
                "key_id": gateway.key_id,
            },
            status=status.HTTP_201_CREATED,
        )


# --------------------------------------------------
# Company: Verify Razorpay Payment
# --------------------------------------------------

class VerifyPaymentView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def post(self, request):
        _require_billing_admin(request)

        serializer = VerifyPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payment = get_object_or_404(
            SubscriptionPayment,
            reference=serializer.validated_data["payment_reference"],
            subscription__company=request.company,
        )

        try:
            subscription = verify_payment(
                payment_reference=payment.reference,
                order_id=serializer.validated_data["razorpay_order_id"],
                payment_id=serializer.validated_data["razorpay_payment_id"],
                signature=serializer.validated_data["razorpay_signature"],
            )
        except PaymentError as exc:
            raise ValidationError({"detail": str(exc)})

        return Response(
            {
                "message": "Payment verified successfully.",
                "payment_status": SubscriptionPayment.Status.PAID,
                "subscription": {
                    "id": subscription.id,
                    "module_key": subscription.module.key,
                    "status": subscription.status,
                    "starts_at": subscription.starts_at,
                    "expires_at": subscription.expires_at,
                },
            },
            status=status.HTTP_200_OK,
        )


# --------------------------------------------------
# Company: Cancel Subscription
# --------------------------------------------------

class CancelSubscriptionView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def post(self, request, subscription_id):
        _require_billing_admin(request)

        subscription = get_object_or_404(
            CompanyModuleSubscription,
            pk=subscription_id,
            company=request.company,
        )

        try:
            subscription = cancel_subscription(subscription)
        except SubscriptionError as exc:
            raise ValidationError({"detail": str(exc)})

        return Response(
            {
                "message": "Subscription cancelled.",
                "subscription_id": subscription.id,
                "status": subscription.status,
            },
            status=status.HTTP_200_OK,
        )
