from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.conf import settings

from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership

from apps.plugin_manager.models import ModuleCatalog
from apps.plugin_manager.services import sync_registered_plugins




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
    Return global module catalog entries with company statistics.
    Includes planned modules that have no registered plugin code yet.
    """
    sync_registered_plugins()

    installation_stats = (
        CompanyModule.objects
        .values("module_key", "status")
        .annotate(company_count=Count("company_id"))
    )

    stats_by_module = {}

    for item in installation_stats:
        stats = stats_by_module.setdefault(
            item["module_key"],
            {
                "installed_companies": 0,
                "uninstalled_companies": 0,
            },
        )

        if item["status"] == CompanyModule.Status.INSTALLED:
            stats["installed_companies"] = item["company_count"]
        elif item["status"] == CompanyModule.Status.UNINSTALLED:
            stats["uninstalled_companies"] = item["company_count"]

    modules = []

    for catalog in ModuleCatalog.objects.all():
        modules.append({
            "key": catalog.key,
            "name": catalog.name,
            "version": catalog.version,
            "description": catalog.description,
            "status": catalog.status,
            "is_registered": catalog.is_registered,
            "installed_companies": stats_by_module.get(
                catalog.key, {}
            ).get("installed_companies", 0),
            "uninstalled_companies": stats_by_module.get(
                catalog.key, {}
            ).get("uninstalled_companies", 0),
        })

    return modules

