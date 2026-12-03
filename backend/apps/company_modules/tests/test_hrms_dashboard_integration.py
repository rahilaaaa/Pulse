from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.models import AttendanceRecord, CompanyHoliday, Employee, LeaveType


class HRMSDashboardIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email="dashboard@example.com", password="TestPassword123!", first_name="Dashboard", last_name="User")
        self.company = Company.objects.create(name="Dashboard Co", industry="Technology", business_email="dashboard@company.example", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE, timezone="Asia/Kolkata")
        self.membership = CompanyMembership.objects.create(user=self.user, company=self.company, status=CompanyMembership.Status.ACTIVE)
        ModuleCatalog.objects.create(key="hrms", name="HRMS", description="HRMS", version="1.0", status=ModuleCatalog.Status.AVAILABLE, is_registered=True, requires_subscription=False)
        CompanyModule.objects.create(company=self.company, module_key="hrms", status=CompanyModule.Status.INSTALLED, is_enabled=True, installed_by=self.user)
        self.role = CompanyRole.objects.create(company=self.company, name="Dashboard", slug="dashboard")
        MembershipRole.objects.create(membership=self.membership, role=self.role)
        self.employee = Employee.objects.create(company=self.company, membership=self.membership, employee_number="EMP-1", first_name="Dashboard", joining_date=date(2026, 1, 1))
        self.leave_type = LeaveType.objects.create(company=self.company, name="Casual", annual_allocation="10.00")
        self.grant("hrms.employee.view")
        self.grant("hrms.attendance.view")
        self.grant("hrms.leave.view")
        self.grant("hrms.holiday.view")
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})

    def grant(self, codename):
        permission, _ = Permission.objects.get_or_create(codename=codename, defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True})
        RolePermission.objects.get_or_create(role=self.role, permission=permission)

    def test_dashboard_returns_only_authorized_self_service_widgets(self):
        CompanyHoliday.objects.create(company=self.company, date=date(2026, 12, 25), name="Holiday")
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("profile", response.data["widgets"])
        self.assertIn("attendance", response.data["widgets"])
        self.assertIn("leave", response.data["widgets"])
        self.assertIn("holidays", response.data["widgets"])
        self.assertNotIn("hr", response.data["widgets"])
        self.assertEqual(response.data["timezone"], "Asia/Kolkata")

    def test_dashboard_hr_summary_requires_management_permissions(self):
        self.grant("hrms.employee.manage")
        self.grant("hrms.attendance.manage")
        self.grant("hrms.leave.decide")
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["widgets"]["hr"]["total_active_employees"], 1)
        self.assertEqual(response.data["widgets"]["hr"]["pending_leave_requests"], 0)

    def test_dashboard_is_blocked_when_hrms_is_disabled(self):
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(is_enabled=False)
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 403)

    def test_dashboard_preserves_free_installation_when_catalog_becomes_paid(self):
        ModuleCatalog.objects.filter(key="hrms").update(requires_subscription=True)
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("profile", response.data["widgets"])

    def test_paid_installation_without_subscription_is_blocked_even_when_catalog_is_free(self):
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(
            entitlement_type=CompanyModule.EntitlementType.PAID,
        )
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 403)


class HRMSTimezoneConfigurationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email="timezone@example.com", password="TestPassword123!")
        self.company = Company.objects.create(name="Timezone Co", industry="Technology", business_email="timezone@company.example", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE)
        self.membership = CompanyMembership.objects.create(user=self.user, company=self.company, status=CompanyMembership.Status.ACTIVE)
        self.role = CompanyRole.objects.create(company=self.company, name="Admin", slug="admin")
        MembershipRole.objects.create(membership=self.membership, role=self.role)
        permission, _ = Permission.objects.get_or_create(codename="company.settings.update", defaults={"name": "Company settings update", "module_key": "company", "source": Permission.Source.CORE, "is_active": True})
        RolePermission.objects.create(role=self.role, permission=permission)
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})

    def test_valid_timezone_is_saved_and_invalid_timezone_is_rejected(self):
        valid = self.client.patch("/api/companies/profile/", {"timezone": "Asia/Kolkata"}, format="json")
        self.assertEqual(valid.status_code, 200)
        self.company.refresh_from_db()
        self.assertEqual(self.company.timezone, "Asia/Kolkata")
        invalid = self.client.patch("/api/companies/profile/", {"timezone": "Not/AZone"}, format="json")
        self.assertEqual(invalid.status_code, 400)

    def test_timezone_update_requires_company_settings_permission(self):
        RolePermission.objects.all().delete()
        response = self.client.patch("/api/companies/profile/", {"timezone": "Asia/Kolkata"}, format="json")
        self.assertEqual(response.status_code, 403)
