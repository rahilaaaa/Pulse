
from django.contrib.auth import get_user_model
from django.core.exceptions import (
    PermissionDenied as DjangoPermissionDenied,
    ValidationError as DjangoValidationError,
)
from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import (
    NotFound,
    PermissionDenied as DRFPermissionDenied,
    ValidationError as DRFValidationError,
)
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authorization.provisioning import (
    provision_company_system_roles,
)
from apps.companies.models import Company
from apps.companies.permissions import CanManageCompany
from apps.companies.serializers.company import (
    CompanyProfileSerializer,
)
from apps.companies.serializers.onboarding import (
    CompanyOnboardingSetupSerializer,
    CompanyOnboardingCompleteSerializer,
)
from apps.companies.services import complete_company_onboarding

from apps.company_modules.services import (
    ModuleNotAvailableError,
    get_company_modules,
)

from apps.memberships.models import CompanyMembership
from apps.memberships.permissions.company_access import HasActiveCompany


class CompanyProfileView(RetrieveUpdateAPIView):
    serializer_class = CompanyProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_permissions(self):
        permissions = [
            IsAuthenticated(),
            HasActiveCompany(),
        ]

        if self.request.method == "PATCH":
            permissions.append(CanManageCompany())

        return permissions

    def get_object(self):
        return self.request.company


class CompanyOnboardingSetupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if (
            not request.user.is_active
            or not request.user.email_verified_at
        ):
            return Response(
                {
                    "detail": (
                        "Please verify your email before setting up a company."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = CompanyOnboardingSetupSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        User = get_user_model()

        with transaction.atomic():
            # Prevent concurrent initial company creation for this user.
            user = (
                User.objects
                .select_for_update()
                .get(pk=request.user.pk)
            )

            if CompanyMembership.objects.filter(user=user).exists():
                return Response(
                    {
                        "detail": (
                            "You already have a company membership."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            company = Company.objects.create(
                **serializer.validated_data,
                status=Company.Status.ACTIVE,
                onboarding_completed=False,
            )

            membership = CompanyMembership.objects.create(
                user=user,
                company=company,
                role=CompanyMembership.Role.OWNER,
                status=CompanyMembership.Status.ACTIVE,
                joined_at=timezone.now(),
            )

            # Provision Company Admin and other system roles.
            # This is inside the same transaction as company creation.
            provision_company_system_roles(company=company)

        return Response(
            {
                "message": "Company created successfully.",
                "company": CompanyProfileSerializer(company).data,
                "membership": {
                    "id": membership.id,
                    "role": membership.role,
                    "status": membership.status,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class CompanyOnboardingStatusView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def get(self, request):
        company = request.company
        membership = request.company_membership

        if (
            not request.user.is_active
            or not request.user.email_verified_at
        ):
            return Response({
                "step": "email_verification_required",
                "onboarding_required": True,
            })

        if not company.onboarding_completed:
            step = (
                "module_selection"
                if membership.role == CompanyMembership.Role.OWNER
                else "company_onboarding_incomplete"
            )

            return Response({
                "step": step,
                "onboarding_required": True,
                "company": {
                    "id": company.id,
                    "name": company.name,
                },
                "membership": {
                    "id": membership.id,
                    "role": membership.role,
                },
            })

        return Response({
            "step": "dashboard",
            "onboarding_required": False,
            "company": {
                "id": company.id,
                "name": company.name,
            },
            "membership": {
                "id": membership.id,
                "role": membership.role,
            },
        })


class CompanyOnboardingCompleteView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
    ]

    def post(self, request):
        serializer = CompanyOnboardingCompleteSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        try:
            company = complete_company_onboarding(
                company=request.company,
                user=request.user,
                module_keys=serializer.validated_data["module_keys"],
            )

        except ModuleNotAvailableError as exc:
            raise NotFound(str(exc))

        except DjangoPermissionDenied as exc:
            raise DRFPermissionDenied(str(exc))

        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages)

        return Response(
            {
                "message": (
                    "Company onboarding completed successfully."
                ),
                "onboarding_completed": company.onboarding_completed,
                "company": {
                    "id": company.id,
                    "name": company.name,
                },
                "installed_modules": [
                    module.module_key
                    for module in get_company_modules(company)
                ],
            },
            status=status.HTTP_200_OK,
        )
