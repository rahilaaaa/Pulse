from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from apps.company_modules.services import (
    get_available_modules,
    get_company_modules,
    install_company_module,
)


@transaction.atomic
def complete_company_onboarding(company, user, module_keys):
    # Lock the company to prevent concurrent completion requests.
    company = Company.objects.select_for_update().get(pk=company.pk)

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

    # Make successful retries safe.
    if company.onboarding_completed:
        return company

    available_keys = {
        module["key"] for module in get_available_modules()
    }

    invalid_keys = set(module_keys) - available_keys

    if invalid_keys:
        raise ValidationError({
            "module_keys": [
                f"Unavailable modules: {', '.join(sorted(invalid_keys))}"
            ]
        })

    # All installations participate in this outer transaction.
    for module_key in module_keys:
        install_company_module(
            company=company,
            user=user,
            module_key=module_key,
        )

    company.onboarding_completed = True
    company.save(update_fields=[
        "onboarding_completed",
        "updated_at",
    ])

    return company