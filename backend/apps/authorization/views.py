
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction

from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import (
    ListAPIView,
    ListCreateAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.db.models import Q

from apps.authorization.models import CompanyRole, Permission
from apps.company_modules.services import get_enabled_module_keys
from apps.authorization.permissions import (
    CanManageCompanyRoles,
    CanViewPermissionCatalog,
    CanUpdateRolePermissions,
)
from apps.authorization.serializers import (
    CompanyRoleSerializer,
    CreateCompanyRoleSerializer,
    PermissionSerializer,
    ReplaceRolePermissionsSerializer,
    UpdateCompanyRoleSerializer,
)
from apps.authorization.services import (
    delete_company_role,
    replace_role_permissions,
    update_company_role,
)
from apps.memberships.permissions.company_access import HasActiveCompany


class CompanyRoleListCreateView(ListCreateAPIView):
    """
    GET  /api/authorization/roles/
    POST /api/authorization/roles/

    List company roles and create custom roles.
    """

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageCompanyRoles,
    ]

    def get_queryset(self):
        return (
            CompanyRole.objects
            .filter(company=self.request.company)
            .prefetch_related("role_permissions__permission")
            .order_by("name")
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CreateCompanyRoleSerializer

        return CompanyRoleSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["company"] = self.request.company
        context["request"] = self.request
        return context


    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        self.perform_create(serializer)

        response_serializer = CompanyRoleSerializer(
            serializer.instance,
            context=self.get_serializer_context(),
        )

        headers = self.get_success_headers(response_serializer.data)

        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
            headers=headers,
        )

    @transaction.atomic
    def perform_create(self, serializer):
        try:
            serializer.save()
        except IntegrityError as exc:
            raise ValidationError(
                {"name": "A role with this name already exists."}
            ) from exc


class CompanyRoleDetailView(RetrieveUpdateDestroyAPIView):
    """
    GET    /api/authorization/roles/<id>/
    PATCH  /api/authorization/roles/<id>/
    PUT    /api/authorization/roles/<id>/
    DELETE /api/authorization/roles/<id>/

    Retrieve, update and delete a company role.
    """

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageCompanyRoles,
    ]

    def get_queryset(self):
        return (
            CompanyRole.objects
            .filter(company=self.request.company)
            .prefetch_related("role_permissions__permission")
        )

    def get_serializer_class(self):
        if self.request.method in {"PATCH", "PUT"}:
            return UpdateCompanyRoleSerializer

        return CompanyRoleSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["company"] = self.request.company
        context["request"] = self.request
        return context

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        role = self.get_object()

        serializer = self.get_serializer(
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)

        try:
            updated_role = update_company_role(
                role=role,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                {"detail": exc.messages}
            ) from exc
        except IntegrityError as exc:
            raise ValidationError(
                {"name": "A role with this name already exists."}
            ) from exc

        response_serializer = CompanyRoleSerializer(
            updated_role,
            context=self.get_serializer_context(),
        )

        return Response(response_serializer.data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        role = self.get_object()

        try:
            delete_company_role(role=role)
        except DjangoValidationError as exc:
            raise ValidationError(
                {"detail": exc.messages}
            ) from exc

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )


class PermissionListView(ListAPIView):
    """
    GET /api/authorization/permissions/

    GET /api/authorization/permissions/?module_key=hrms

    Return active permissions from the permission catalog.
    This endpoint is read-only.
    """

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanViewPermissionCatalog,
    ]

    serializer_class = PermissionSerializer

    def get_queryset(self):
        # Plugin permissions appear only while their module is installed
        # and enabled for this company. Core permissions always appear.
        enabled_modules = get_enabled_module_keys(self.request.company)

        queryset = Permission.objects.filter(
            is_active=True,
        ).filter(
            ~Q(source=Permission.Source.PLUGIN)
            | Q(module_key__in=enabled_modules),
        ).order_by("module_key", "codename")

        module_key = self.request.query_params.get("module_key")

        if module_key:
            queryset = queryset.filter(
                module_key=module_key,
            )

        return queryset


class ReplaceCompanyRolePermissionsView(APIView):
    """
    PUT /api/authorization/roles/<role_id>/permissions/

    Replace all permissions assigned to a company role.
    """

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanUpdateRolePermissions,
    ]

    def put(self, request, role_id):
        try:
            role = CompanyRole.objects.get(
                pk=role_id,
                company=request.company,
            )
        except CompanyRole.DoesNotExist:
            raise NotFound("Role not found.")

        serializer = ReplaceRolePermissionsSerializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        try:
            replace_role_permissions(
                role=role,
                permission_ids=serializer.validated_data[
                    "permission_ids"
                ],
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                {"detail": exc.messages}
            ) from exc

        updated_role = (
            CompanyRole.objects
            .filter(
                pk=role.pk,
                company=request.company,
            )
            .prefetch_related("role_permissions__permission")
            .get()
        )

        response_serializer = CompanyRoleSerializer(
            updated_role,
            context={"request": request, "company": request.company},
        )

        return Response(response_serializer.data)
