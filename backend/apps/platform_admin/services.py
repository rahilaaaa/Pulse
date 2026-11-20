from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.conf import settings

from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership



def get_platform_admin_overview():
    company_stats = Company.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status="active")),
        pending=Count("id", filter=Q(status="pending")),
        suspended=Count("id", filter=Q(status="suspended")),
    )

    User = get_user_model()

    user_stats = User.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
    )

    active_memberships = CompanyMembership.objects.filter(
        status="active"
    ).count()

    installed_modules = CompanyModule.objects.filter(
        status="installed"
    ).count()

    return {
        "companies": company_stats,
        "users": user_stats,
        "active_memberships": active_memberships,
        "installed_modules": installed_modules,
    }



def get_platform_admin_companies_queryset():
    return Company.objects.annotate(
        active_memberships_count=Count(
            "memberships",
            filter=Q(memberships__status="active"),
            distinct=True,
        ),
        pending_memberships_count=Count(
            "memberships",
            filter=Q(memberships__status="pending"),
            distinct=True,
        ),
        installed_modules_count=Count(
            "installed_modules",
            filter=Q(installed_modules__status="installed"),
            distinct=True,
        ),
    )


def get_platform_admin_modules():
    """
    Return registered platform modules with company installation statistics.
    """

    installation_stats = (
        CompanyModule.objects
        .values("module_key", "status")
        .annotate(company_count=Count("company_id"))
    )

    stats_by_module = {}

    for item in installation_stats:
        module_key = item["module_key"]
        module_status = item["status"]

        stats_by_module.setdefault(
            module_key,
            {
                "installed_companies": 0,
                "uninstalled_companies": 0,
            },
        )

        if module_status == CompanyModule.Status.INSTALLED:
            stats_by_module[module_key]["installed_companies"] = (
                item["company_count"]
            )

        elif module_status == CompanyModule.Status.UNINSTALLED:
            stats_by_module[module_key]["uninstalled_companies"] = (
                item["company_count"]
            )

    registry = settings.PULSE_PLUGIN_REGISTRY

    modules = []

    for manifest in registry.get_all_plugins():
        module_stats = stats_by_module.get(
            manifest.key,
            {
                "installed_companies": 0,
                "uninstalled_companies": 0,
            },
        )

        modules.append({
            "key": manifest.key,
            "name": manifest.name,
            "version": manifest.version,
            "description": manifest.description,
            **module_stats,
        })

    return modules