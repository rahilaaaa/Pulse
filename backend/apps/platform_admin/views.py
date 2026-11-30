from django.db.models import Q
from django.conf import settings
from rest_framework.exceptions import NotFound
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.utils import timezone
from apps.company_modules.models import CompanyModule
from rest_framework import status       
from apps.companies.models import Company
from .pagination import PlatformAdminPagination
from rest_framework.generics import ListAPIView
from .permissions import IsPlatformAdmin
from .serializers import (
    PlatformAdminOverviewSerializer,
    CompanyListSerializer,
    CompanyDetailSerializer,
    PlatformAdminModuleSerializer,
    PlatformAdminModuleCompanySerializer,
)
from .services import (
    get_platform_admin_overview,
    get_platform_admin_companies_queryset,
    get_platform_admin_modules,
)


from apps.plugin_manager.models import ModuleCatalog
from apps.plugin_manager.services import set_module_status, sync_registered_plugins
from django.db import transaction

from .serializers import UpdateModuleStatusSerializer


class PlatformAdminAccessView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        allowed = IsPlatformAdmin().has_permission(request, self)

        return Response({
            "is_platform_admin": allowed,
        })


class PlatformAdminOverviewView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        data = get_platform_admin_overview()
        serializer = PlatformAdminOverviewSerializer(data)

        return Response(serializer.data)


class PlatformAdminCompanyListView(generics.ListAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = CompanyListSerializer
    pagination_class = PlatformAdminPagination

    def get_queryset(self):
        queryset = get_platform_admin_companies_queryset()
        params = self.request.query_params

        search = params.get("search", "").strip()
        status = params.get("status", "").strip()
        industry = params.get("industry", "").strip()
        ordering = params.get("ordering", "-created_at").strip()

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(business_email__icontains=search)
                | Q(industry__icontains=search)
            )

        if status:
            if status not in Company.Status.values:
                raise ValidationError({
                    "status": "Invalid company status."
                })

            queryset = queryset.filter(status=status)

        if industry:
            queryset = queryset.filter(industry__iexact=industry)

        allowed_ordering = {
            "name",
            "-name",
            "created_at",
            "-created_at",
            "status",
            "-status",
        }

        if ordering not in allowed_ordering:
            raise ValidationError({
                "ordering": "Invalid ordering field."
            })

        return queryset.order_by(ordering, "id")


class PlatformAdminCompanyDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = CompanyDetailSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return get_platform_admin_companies_queryset()



class PlatformAdminCompanyStatusView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, pk, action):
        company = get_object_or_404(Company, pk=pk)

        if action == "suspend":
            if company.status == Company.Status.SUSPENDED:
                return Response(
                    {"detail": "Company is already suspended."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            company.status = Company.Status.SUSPENDED

        elif action == "activate":
            if company.status == Company.Status.ACTIVE:
                return Response(
                    {"detail": "Company is already active."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            company.status = Company.Status.ACTIVE

        else:
            return Response(
                {"detail": "Invalid company action."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        company.updated_at = timezone.now()
        company.save(update_fields=["status", "updated_at"])

        return Response({
            "detail": f"Company {action}d successfully.",
            "company": CompanyDetailSerializer(company).data,
        })


class PlatformAdminModuleListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        modules = get_platform_admin_modules()

        serializer = PlatformAdminModuleSerializer(
            modules,
            many=True,
        )

        return Response(serializer.data)


class PlatformAdminModuleCompaniesView(ListAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = PlatformAdminModuleCompanySerializer
    pagination_class = PlatformAdminPagination

    def get_queryset(self):
        module_key = self.kwargs["module_key"]

        # Ensure registered plugins have catalog entries.
        sync_registered_plugins()

        if not ModuleCatalog.objects.filter(key=module_key).exists():
            raise NotFound("Module not found.")

        return (
            CompanyModule.objects
            .filter(
                module_key=module_key,
                status=CompanyModule.Status.INSTALLED,
            )
            .select_related("company")
            .order_by("company__name", "company_id")
        )


class PlatformAdminModuleAvailabilityView(APIView):
    permission_classes = [IsPlatformAdmin]

    @transaction.atomic
    def patch(self, request, module_key):
        serializer = UpdateModuleStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            module = set_module_status(
                module_key=module_key,
                status=serializer.validated_data["status"],
                user=request.user,
            )
        except ModuleCatalog.DoesNotExist:
            raise NotFound("Module not found.")
        except ValueError as exc:
            raise ValidationError({"status": str(exc)})

        return Response({
            "key": module.key,
            "name": module.name,
            "status": module.status,
            "is_registered": module.is_registered,
        })
