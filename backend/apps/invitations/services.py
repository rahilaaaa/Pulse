
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from html import escape
from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from apps.authorization.models import CompanyRole
from apps.companies.models import Company
from apps.invitations.models import (
    Invitation,
    InvitationRole,
    InvitationResendAttempt,
)
from apps.memberships.models import CompanyMembership, MembershipRole
from django.contrib.auth import get_user_model


User = get_user_model()

INVITATION_EXPIRY_DAYS = 7
MAX_INVITATION_RESENDS = 3
RESEND_WINDOW = timedelta(hours=1)


def generate_invitation_token():
    """Generate a cryptographically secure invitation token."""
    return secrets.token_urlsafe(32)


def hash_invitation_token(token):
    """Return the SHA-256 hash of the invitation token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()



def send_invitation_email(invitation, raw_token):
    """Send a styled HTML invitation email with a plain-text fallback."""

    frontend_url = settings.FRONTEND_URL.rstrip("/")
    invitation_url = (
        f"{frontend_url}/accept-invitation?token={raw_token}"
    )

    company_name = escape(invitation.company.name)
    safe_invitation_url = escape(invitation_url, quote=True)

    subject = f"Invitation to join {invitation.company.name}"

    # Plain-text fallback for email clients that do not support HTML.
    text_message = (
        f"You have been invited to join {invitation.company.name} on Pulse.\n\n"
        f"Accept your invitation here:\n{invitation_url}\n\n"
        f"This invitation expires in {INVITATION_EXPIRY_DAYS} days.\n\n"
        "If you were not expecting this invitation, you can ignore this email."
    )

    # HTML email with a clickable invitation button.
    html_message = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Pulse Invitation</title>
    </head>
    <body style="
        margin: 0;
        padding: 40px 16px;
        background-color: #f4f6fa;
        font-family: Arial, Helvetica, sans-serif;
        color: #202938;
    ">
        <table role="presentation" width="100%" cellspacing="0"
               cellpadding="0" border="0">
            <tr>
                <td align="center">
                    <table role="presentation" width="100%" cellspacing="0"
                           cellpadding="0" border="0"
                           style="
                               max-width: 560px;
                               background-color: #ffffff;
                               border: 1px solid #e5eaf1;
                               border-radius: 12px;
                           ">
                        <tr>
                            <td style="padding: 32px 36px;">

                                <h2 style="
                                    margin: 0 0 32px;
                                    font-size: 25px;
                                    color: #2563eb;
                                ">
                                    Pulse
                                </h2>

                                <h1 style="
                                    margin: 0 0 16px;
                                    font-size: 25px;
                                    line-height: 1.4;
                                    color: #172033;
                                ">
                                    You're invited to join {company_name}!
                                </h1>

                                <p style="
                                    margin: 0 0 16px;
                                    font-size: 15px;
                                    line-height: 1.7;
                                    color: #526075;
                                ">
                                    Hello,
                                </p>

                                <p style="
                                    margin: 0 0 28px;
                                    font-size: 15px;
                                    line-height: 1.7;
                                    color: #526075;
                                ">
                                    You've been invited to join
                                    <strong>{company_name}</strong>
                                    on Pulse. Accept your invitation
                                    to get started with your team.
                                </p>

                                <table role="presentation" cellspacing="0"
                                       cellpadding="0" border="0">
                                    <tr>
                                        <td align="center"
                                            bgcolor="#2563eb"
                                            style="border-radius: 8px;">
                                            <a href="{safe_invitation_url}"
                                               target="_blank"
                                               style="
                                                   display: inline-block;
                                                   padding: 14px 30px;
                                                   color: #ffffff;
                                                   font-size: 15px;
                                                   font-weight: bold;
                                                   text-decoration: none;
                                                   border-radius: 8px;
                                               ">
                                                Accept Invitation
                                            </a>
                                        </td>
                                    </tr>
                                </table>

                                <p style="
                                    margin: 24px 0 0;
                                    font-size: 13px;
                                    color: #64748b;
                                    line-height: 1.6;
                                ">
                                    This invitation expires in
                                    {INVITATION_EXPIRY_DAYS} days.
                                </p>

                                <hr style="
                                    margin: 28px 0;
                                    border: none;
                                    border-top: 1px solid #e5eaf1;
                                ">

                                <p style="
                                    margin: 0 0 10px;
                                    font-size: 12px;
                                    line-height: 1.6;
                                    color: #64748b;
                                ">
                                    If the button doesn't work, copy and
                                    paste this link into your browser:
                                </p>

                                <p style="
                                    margin: 0 0 20px;
                                    font-size: 12px;
                                    line-height: 1.6;
                                    word-break: break-all;
                                ">
                                    <a href="{safe_invitation_url}"
                                       style="color: #2563eb;">
                                        {safe_invitation_url}
                                    </a>
                                </p>

                                <p style="
                                    margin: 0;
                                    font-size: 12px;
                                    color: #94a3b8;
                                    line-height: 1.6;
                                ">
                                    If you weren't expecting this invitation,
                                    you can safely ignore this email.
                                </p>

                            </td>
                        </tr>
                    </table>

                    <p style="
                        margin-top: 20px;
                        font-size: 12px;
                        color: #94a3b8;
                    ">
                        Sent by Pulse
                    </p>

                </td>
            </tr>
        </table>
    </body>
    </html>
    """

    email = EmailMultiAlternatives(
        subject=subject,
        body=text_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[invitation.email],
    )

    email.attach_alternative(html_message, "text/html")
    email.send(fail_silently=False)


def _get_invitation_custom_roles(invitation):
    """Return validated custom-role assignments for an invitation."""
    invitation_roles = list(
        InvitationRole.objects
        .select_related("role")
        .filter(invitation=invitation)
    )

    if not invitation_roles:
        raise ValidationError(
            "This invitation has no assigned roles. "
            "Create a new invitation with valid custom roles."
        )

    for assignment in invitation_roles:
        if assignment.role.company_id != invitation.company_id:
            raise ValidationError(
                "An invitation contains a role from another company."
            )

        if assignment.role.is_system:
            raise ValidationError(
                "System roles cannot be assigned through invitations."
            )

    return invitation_roles

@transaction.atomic
def create_invitation(company, email, role_ids, invited_by):
    """
    Create a company invitation with one or more assigned roles.

    Returns:
        tuple: (invitation, raw_token)
    """

    email = email.strip().lower()
    role_ids = list(role_ids)
    now = timezone.now()

    # At least one role is mandatory.
    if not role_ids:
        raise ValidationError({
            "role_ids": "At least one role must be assigned."
        })

    # Validate role IDs.
    if any(
        isinstance(role_id, bool)
        or not isinstance(role_id, int)
        or role_id <= 0
        for role_id in role_ids
    ):
        raise ValidationError({
            "role_ids": "Role IDs must be valid positive integers."
        })

    # Reject duplicate role IDs.
    if len(role_ids) != len(set(role_ids)):
        raise ValidationError({
            "role_ids": "Duplicate role IDs are not allowed."
        })

    # Validate selected roles against the current company.
    selected_roles = list(
        CompanyRole.objects
        .select_for_update()
        .filter(
            company=company,
            pk__in=role_ids,
        )
    )

    if len(selected_roles) != len(role_ids):
        raise ValidationError({
            "role_ids": (
                "One or more roles do not belong to this company."
            )
        })

    # Invitations may assign custom roles only, never system roles.
    if any(role.is_system for role in selected_roles):
        raise ValidationError({
            "role_ids": (
                "System roles cannot be assigned through invitations. "
                "Select custom roles instead."
            )
        })

    # Check whether this email already has a company membership.
    existing_membership = CompanyMembership.objects.filter(
        company=company,
        user__email__iexact=email,
    ).first()

    if existing_membership:
        membership_errors = {
            CompanyMembership.Status.ACTIVE:
                "This user is already a member of the company.",
            CompanyMembership.Status.SUSPENDED:
                "This user's membership is suspended.",
            CompanyMembership.Status.PENDING:
                "This user already has a pending membership.",
            CompanyMembership.Status.REMOVED:
                "This user's previous membership was removed.",
        }

        error_message = membership_errors.get(
            existing_membership.status
        )

        if error_message:
            raise ValidationError({
                "email": error_message
            })

    # Expire previous pending invitations that have passed their expiry.
    Invitation.objects.filter(
        company=company,
        email=email,
        status=Invitation.Status.PENDING,
        expires_at__lte=now,
    ).update(
        status=Invitation.Status.EXPIRED,
        updated_at=now,
    )

    # Prevent duplicate pending invitations.
    existing_invitation = Invitation.objects.filter(
        company=company,
        email=email,
        status=Invitation.Status.PENDING,
    ).exists()

    if existing_invitation:
        raise ValidationError({
            "email": (
                "A pending invitation already exists for this email."
            )
        })

    raw_token = generate_invitation_token()

    # Use a nested atomic block so an IntegrityError can be handled
    # without breaking the surrounding transaction.
    try:
        with transaction.atomic():
            invitation = Invitation.objects.create(
                company=company,
                email=email,
                token_hash=hash_invitation_token(raw_token),
                invited_by=invited_by,
                expires_at=now + timedelta(
                    days=INVITATION_EXPIRY_DAYS
                ),
                last_sent_at=now,
            )

    except IntegrityError as exc:
        raise ValidationError({
            "email": (
                "A pending invitation already exists for this email."
            )
        }) from exc

    # Save all selected roles in the same transaction.
    InvitationRole.objects.bulk_create([
        InvitationRole(
            invitation=invitation,
            role=role,
        )
        for role in selected_roles
    ])

    return invitation, raw_token


@transaction.atomic
def resend_invitation(invitation_id, company):
    """
    Resend a pending or expired invitation.

    Policy:
    - Maximum 3 resends per rolling hour.
    - Initial invitation does not count as a resend.
    - A new token invalidates the previous token.
    - Expiry is extended by 7 days.
    """

    invitation = (
        Invitation.objects
        .select_for_update()
        .filter(
            id=invitation_id,
            company=company,
        )
        .first()
    )

    if invitation is None:
        raise ValidationError("Invitation not found.")

    if invitation.status not in [
        Invitation.Status.PENDING,
        Invitation.Status.EXPIRED,
    ]:
        raise ValidationError(
            "Only pending or expired invitations can be resent."
        )

    now = timezone.now()

    # Prevent restoring an expired invitation when another
    # pending invitation already exists for the same email.
    another_pending = Invitation.objects.filter(
        company=company,
        email=invitation.email,
        status=Invitation.Status.PENDING,
    ).exclude(
        id=invitation.id,
    ).exists()

    if another_pending:
        raise ValidationError(
            "A newer pending invitation already exists for this email."
        )

    # Prevent sending invitations to existing company members.
    existing_membership = CompanyMembership.objects.filter(
        company=company,
        user__email__iexact=invitation.email,
    ).exists()

    if existing_membership:
        raise ValidationError(
            "A membership already exists for this user. "
            "The invitation cannot be resent."
        )

    # Do not resend invitations whose role assignments were removed,
    # or whose assignments are no longer valid custom roles.
    _get_invitation_custom_roles(invitation)

    # Count resend attempts within the previous hour.
    window_start = now - RESEND_WINDOW

    recent_attempts = InvitationResendAttempt.objects.filter(
        invitation=invitation,
        created_at__gt=window_start,
    ).count()

    if recent_attempts >= MAX_INVITATION_RESENDS:
        raise ValidationError(
            "Maximum of 3 resends per hour reached. Try again later."
        )

    # Generate a new secure token.
    raw_token = generate_invitation_token()

    invitation.token_hash = hash_invitation_token(raw_token)
    invitation.status = Invitation.Status.PENDING
    invitation.expires_at = now + timedelta(
        days=INVITATION_EXPIRY_DAYS
    )
    invitation.last_sent_at = now
    invitation.resend_count += 1

    invitation.save(
        update_fields=[
            "token_hash",
            "status",
            "expires_at",
            "last_sent_at",
            "resend_count",
            "updated_at",
        ]
    )

    # Record this resend attempt.
    InvitationResendAttempt.objects.create(
        invitation=invitation,
    )

    # Send email only after the database transaction commits.
    transaction.on_commit(
        lambda: send_invitation_email(invitation, raw_token)
    )

    return invitation


def accept_invitation(raw_token, user):
    """
    Accept an invitation for an authenticated, verified user.

    Assign all invitation roles to the resulting company membership.

    Returns:
        CompanyMembership
    """

    token_hash = hash_invitation_token(raw_token)
    expired = False
    membership = None

    with transaction.atomic():
        invitation = (
            Invitation.objects
            .select_for_update()
            .select_related("company")
            .filter(token_hash=token_hash)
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

        else:
            if invitation.company.status != Company.Status.ACTIVE:
                raise ValidationError(
                    "Cannot accept an invitation because this company is not active."
                )

            if user.email.strip().lower() != invitation.email.strip().lower():
                raise ValidationError(
                    "This invitation belongs to a different email address."
                )

            if not user.is_active or not user.email_verified_at:
                raise ValidationError(
                    "Your account must be active and email verified."
                )

            # Revalidate role assignments at acceptance time. Invitations
            # may contain custom roles only, belonging to this company.
            invitation_roles = _get_invitation_custom_roles(invitation)

            selected_role_ids = [
                assignment.role_id
                for assignment in invitation_roles
            ]

            # Find an existing membership, if one exists.
            membership = (
                CompanyMembership.objects
                .select_for_update()
                .filter(
                    user=user,
                    company=invitation.company,
                )
                .first()
            )

            if membership is None:
                membership = CompanyMembership.objects.create(
                    user=user,
                    company=invitation.company,
                    role=CompanyMembership.Role.MEMBER,
                    status=CompanyMembership.Status.ACTIVE,
                    joined_at=now,
                )

            else:
                if membership.status != CompanyMembership.Status.PENDING:
                    raise ValidationError(
                        "You already have a membership in this company."
                    )

                # Never overwrite an existing protected membership.
                has_protected_role = MembershipRole.objects.filter(
                    membership=membership,
                    role__is_protected=True,
                ).exists()

                if has_protected_role:
                    raise ValidationError(
                        "A membership holding a protected role cannot be modified."
                    )

                membership.role = CompanyMembership.Role.MEMBER
                membership.status = CompanyMembership.Status.ACTIVE
                membership.joined_at = now

                membership.save(
                    update_fields=[
                        "role",
                        "status",
                        "joined_at",
                        "updated_at",
                    ]
                )

            # Replace any existing assignments on a pending membership.
            MembershipRole.objects.filter(
                membership=membership,
            ).delete()

            MembershipRole.objects.bulk_create([
                MembershipRole(
                    membership=membership,
                    role_id=role_id,
                )
                for role_id in selected_role_ids
            ])

            # Mark invitation accepted only after role assignment succeeds.
            invitation.status = Invitation.Status.ACCEPTED
            invitation.accepted_at = now

            invitation.save(
                update_fields=[
                    "status",
                    "accepted_at",
                    "updated_at",
                ]
            )

    # Raise outside the transaction so the EXPIRED status is committed.
    if expired:
        raise ValidationError("This invitation has expired.")

    return membership



def register_and_accept_invitation(
    raw_token,
    first_name,
    last_name,
    password,
):
    """
    Create a new verified user and accept their invitation atomically.

    The invitation determines the user's email, company, and roles.
    """

    expired = False
    user = None
    membership = None

    with transaction.atomic():
        token_hash = hash_invitation_token(raw_token)

        invitation = (
            Invitation.objects
            .select_for_update()
            .select_related("company")
            .filter(token_hash=token_hash)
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

        else:
            if invitation.company.status != Company.Status.ACTIVE:
                raise ValidationError(
                    "This company is not currently active."
                )

            email = invitation.email.strip().lower()

            if User.objects.filter(email__iexact=email).exists():
                raise ValidationError({
                    "email": (
                        "An account already exists for this email. "
                        "Please sign in to accept the invitation."
                    )
                })

            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        email=email,
                        password=password,
                        first_name=first_name.strip(),
                        last_name=last_name.strip(),
                        is_active=True,
                        email_verified_at=now,
                    )

            except IntegrityError as exc:
                raise ValidationError({
                    "email": (
                        "An account already exists for this email. "
                        "Please sign in to accept the invitation."
                    )
                }) from exc

            membership = accept_invitation(
                raw_token=raw_token,
                user=user,
            )

    # Raise after the transaction commits so EXPIRED is persisted.
    if expired:
        raise ValidationError("This invitation has expired.")

    return user, membership

