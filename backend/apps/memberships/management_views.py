
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError as DRFValidationError,
)
from rest_framework.generics import ListAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated

from apps.authorization.permissions import HasCompanyPermission
from apps.authorization.services import replace_membership_roles
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.memberships.permissions.company_access import HasActiveCompany
from apps.memberships.permissions.company_management import CanManageMemberships
from apps.memberships.management_serializers import (
    CompanyMemberSerializer,
    UpdateCompanyMemberSerializer,
)


def company_member_queryset(company):
    """
    Return company memberships with related user and assigned roles
    efficiently loaded.
    """

    return (
        CompanyMembership.objects
        .filter(company=company)
        .select_related("user")
        .prefetch_related(
            Prefetch(
                "role_assignments",
                queryset=(
                    MembershipRole.objects
                    .select_related("role")
                    .order_by("role__name")
                ),
            )
        )
    )


class CompanyMemberListView(ListAPIView):
    """
    GET /api/memberships/members/

    List members belonging to the active company.
    Requires users.view.
    """

    serializer_class = CompanyMemberSerializer

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        HasCompanyPermission,
    ]

    permission_codename = "users.view"

    def get_queryset(self):
        return (
            company_member_queryset(self.request.company)
            .order_by("-created_at")
        )


class CompanyMemberDetailView(RetrieveUpdateAPIView):
    """
    GET   /api/memberships/members/<id>/
    PATCH /api/memberships/members/<id>/

    GET requires users.view.

    PATCH checks operation-specific permissions:
    - role_ids: roles.assign
    - status=active: users.update
    - status=suspended/removed: users.deactivate
    """

    http_method_names = ["get", "patch", "head", "options"]

    permission_codename = "users.view"

    def get_permissions(self):
        permissions = [
            IsAuthenticated(),
            HasActiveCompany(),
        ]

        if self.request.method in {"GET", "HEAD"}:
            permissions.append(HasCompanyPermission())

        elif self.request.method == "PATCH":
            permissions.append(CanManageMemberships())

        return permissions

    def get_queryset(self):
        return company_member_queryset(self.request.company)

    def get_object(self):
        return get_object_or_404(
            self.get_queryset(),
            pk=self.kwargs["pk"],
        )

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return UpdateCompanyMemberSerializer

        return CompanyMemberSerializer

    @transaction.atomic
    def perform_update(self, serializer):
        # Lock the target membership until this transaction completes.
        target = (
            CompanyMembership.objects
            .select_for_update()
            .get(
                pk=serializer.instance.pk,
                company=self.request.company,
            )
        )

        actor = self.request.company_membership

        if target.pk == actor.pk:
            raise PermissionDenied(
                "You cannot modify your own membership."
            )

        # Protect memberships holding the protected Company Admin role.
        has_protected_role = MembershipRole.objects.filter(
            membership=target,
            role__company_id=self.request.company.pk,
            role__is_protected=True,
        ).exists()

        if has_protected_role:
            raise PermissionDenied(
                "Memberships holding protected roles cannot be "
                "modified here."
            )

        role_ids = serializer.validated_data.pop(
            "role_ids",
            None,
        )

        if role_ids is not None:
            try:
                replace_membership_roles(
                    membership=target,
                    role_ids=role_ids,
                )
            except DjangoValidationError as exc:
                raise DRFValidationError(
                    exc.messages
                ) from exc

        # Ensure serializer.save() updates the locked instance.
        serializer.instance = target
        serializer.save()
