from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.companies.models import Company
from apps.memberships.models import CompanyMembership


@transaction.atomic
def complete_company_onboarding(company, user):
    company = Company.objects.select_for_update().get(
        pk=company.pk
    )

    if company.status != Company.Status.ACTIVE:
        raise ValidationError("This company is not active.")

    membership = CompanyMembership.objects.filter(
        company=company,
        user=user,
        status=CompanyMembership.Status.ACTIVE,
    ).first()

    if membership is None:
        raise PermissionDenied(
            "You do not have an active membership in this company."
        )

    allowed_roles = {
        CompanyMembership.Role.OWNER,
        CompanyMembership.Role.ADMIN,
    }

    if membership.role not in allowed_roles:
        raise PermissionDenied(
            "Only company owners and admins can complete onboarding."
        )

    if company.onboarding_completed:
        return company

    company.onboarding_completed = True
    company.save(
        update_fields=["onboarding_completed", "updated_at"]
    )

    return company