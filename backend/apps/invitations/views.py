
from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import ValidationError, NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.companies.models import Company
from apps.invitations.services import hash_invitation_token

from apps.invitations.models import Invitation

from apps.invitations.serializers import (
    CreateInvitationSerializer,
    InvitationSerializer,
    AcceptInvitationSerializer,
    ValidateInvitationSerializer,
    AcceptNewUserInvitationSerializer,
)
from apps.invitations.services import (
    create_invitation,
    accept_invitation,
    resend_invitation,
    send_invitation_email,
    register_and_accept_invitation,
)
from apps.invitations.permissions import CanManageInvitations
from apps.memberships.permissions.company_access import HasActiveCompany

from django.contrib.auth import get_user_model
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.services.auth_cookies import set_refresh_cookie


User = get_user_model()

class CompanyInvitationListCreateView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageInvitations,
    ]

    permission_map = {
        "GET": {"users.view"},
        "POST": {"users.invite", "roles.assign"},
    }

    def get(self, request):
        """List invitations belonging to the active company."""

        invitations = (
            request.company.invitations
            .select_related("invited_by")
            .prefetch_related("role_assignments__role")
            .order_by("-created_at")
        )

        serializer = InvitationSerializer(
            invitations,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):
        """Create a new company invitation with assigned roles."""

        serializer = CreateInvitationSerializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        role_ids = serializer.validated_data["role_ids"]

        try:
            invitation, raw_token = create_invitation(
                company=request.company,
                email=email,
                role_ids=role_ids,
                invited_by=request.user,
            )

        except IntegrityError as exc:
            raise ValidationError({
                "email": (
                    "A pending invitation already exists "
                    "for this email."
                )
            }) from exc

        # Send invitation email only after database commit.
        transaction.on_commit(
            lambda: send_invitation_email(
                invitation,
                raw_token,
            )
        )

        return Response(
            {
                "message": "Invitation created successfully.",
                "invitation": InvitationSerializer(
                    invitation
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ResendInvitationView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageInvitations,
    ]

    permission_map = {
        "POST": {"users.invite"},
    }

    def post(self, request, invitation_id):
        """Resend an existing pending or expired invitation."""

        invitation = Invitation.objects.filter(
            id=invitation_id,
            company=request.company,
        ).first()

        if invitation is None:
            raise NotFound("Invitation not found.")

        updated_invitation = resend_invitation(
            invitation_id=invitation_id,
            company=request.company,
        )

        return Response(
            {
                "message": "Invitation resent successfully.",
                "invitation": InvitationSerializer(
                    updated_invitation
                ).data,
            },
            status=status.HTTP_200_OK,
        )


class AcceptInvitationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Accept an invitation using its secure token."""

        serializer = AcceptInvitationSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        membership = accept_invitation(
            raw_token=serializer.validated_data["token"],
            user=request.user,
        )

        return Response(
            {
                "message": "Invitation accepted successfully.",
                "company": {
                    "id": membership.company_id,
                    "name": membership.company.name,
                },
                "membership": {
                    "id": membership.id,
                    "roles": [
                        {
                            "id": assignment.role_id,
                            "name": assignment.role.name,
                            "slug": assignment.role.slug,
                        }
                        for assignment in (
                            membership.role_assignments.select_related(
                                "role"
                            )
                        )
                    ],
                    "status": membership.status,
                    "joined_at": membership.joined_at,
                },
            },
            status=status.HTTP_200_OK,
        )


class ValidateInvitationView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        serializer = ValidateInvitationSerializer(
            data={"token": request.query_params.get("token", "")}
        )
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data["token"]


        expired = False

        with transaction.atomic():
            invitation = (
                Invitation.objects
                .select_for_update()
                .select_related("company")
                .filter(
                    token_hash=hash_invitation_token(token)
                )
                .first()
            )

            if invitation is None:
                raise ValidationError("Invalid invitation token.")

            if invitation.status != Invitation.Status.PENDING:
                raise ValidationError(
                    "This invitation is no longer available."
                )

            now = timezone.now()

            if invitation.expires_at <= now:
                invitation.status = Invitation.Status.EXPIRED
                invitation.save(
                    update_fields=["status", "updated_at"]
                )
                expired = True

            elif invitation.company.status != Company.Status.ACTIVE:
                raise ValidationError(
                    "This company is not currently active."
                    )
            else:
                account_exists = User.objects.filter(
                    email__iexact=invitation.email
                ).exists()

                response_data = {
                    "email": invitation.email,
                    "company": {
                        "id": invitation.company_id,
                        "name": invitation.company.name,
                    },
                    "account_exists": account_exists,
                    "expires_at": invitation.expires_at,
                }

        if expired:
            raise ValidationError("This invitation has expired.")

        response = Response(
            response_data,
            status=status.HTTP_200_OK,
        )
        response["Cache-Control"] = "no-store"
        return response


@method_decorator(csrf_protect, name="dispatch")
class AcceptNewUserInvitationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = AcceptNewUserInvitationSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        user, membership = register_and_accept_invitation(
            raw_token=data["token"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            password=data["password"],
        )

        refresh = RefreshToken.for_user(user)

        response = Response(
            {
                "message": "Account created and invitation accepted.",
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "email_verified": bool(user.email_verified_at),
                },
                "company": {
                    "id": membership.company_id,
                    "name": membership.company.name,
                },
                "membership": {
                    "id": membership.id,
                    "status": membership.status,
                    "roles": [
                        {
                            "id": assignment.role_id,
                            "name": assignment.role.name,
                            "slug": assignment.role.slug,
                        }
                        for assignment in (
                            membership.role_assignments.select_related(
                                "role"
                            )
                        )
                    ],
                },
                "access": str(refresh.access_token),
            },
            status=status.HTTP_201_CREATED,
        )

        set_refresh_cookie(response, str(refresh))

        return response


class RevokeInvitationView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageInvitations,
    ]

    permission_map = {
        "PATCH": {"users.invite"},
    }

    def patch(self, request, invitation_id):
        """Revoke a pending invitation."""

        now = timezone.now()
        expired = False

        with transaction.atomic():
            invitation = (
                Invitation.objects
                .select_for_update()
                .filter(
                    id=invitation_id,
                    company=request.company,
                )
                .first()
            )

            if invitation is None:
                raise NotFound("Invitation not found.")

            if invitation.status != Invitation.Status.PENDING:
                raise ValidationError(
                    "Only pending invitations can be revoked."
                )

            if invitation.expires_at <= now:
                invitation.status = Invitation.Status.EXPIRED

                invitation.save(
                    update_fields=[
                        "status",
                        "updated_at",
                    ]
                )

                expired = True

            else:
                invitation.status = Invitation.Status.REVOKED
                invitation.revoked_at = now

                invitation.save(
                    update_fields=[
                        "status",
                        "revoked_at",
                        "updated_at",
                    ]
                )

        if expired:
            return Response(
                {
                    "detail": "This invitation has expired."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "message": "Invitation revoked successfully.",
                "invitation": InvitationSerializer(
                    invitation
                ).data,
            },
            status=status.HTTP_200_OK,
        )
