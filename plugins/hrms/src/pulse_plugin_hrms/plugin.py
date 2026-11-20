
from pulse_plugin_sdk import PluginManifest, PluginPermission


class HRMSPlugin:
    manifest = PluginManifest(
        key="hrms",
        name="HRMS",
        version="1.0.0",
        description="Human Resource Management System",
        api_version="1.0",
        django_app_config="pulse_plugin_hrms.apps.HRMSConfig",
        url_prefix="hrms",
        url_module="pulse_plugin_hrms.urls",
        permissions=(
            # Employees
            PluginPermission(
                codename="hrms.employees.view",
                name="View employees",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.employees.create",
                name="Create employees",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.employees.update",
                name="Update employees",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.employees.delete",
                name="Delete employees",
                is_active=False,
            ),

            # Departments
            PluginPermission(
                codename="hrms.departments.view",
                name="View departments",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.departments.manage",
                name="Manage departments",
                is_active=False,
            ),

            # Designations
            PluginPermission(
                codename="hrms.designations.view",
                name="View designations",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.designations.manage",
                name="Manage designations",
                is_active=False,
            ),

            # Attendance
            PluginPermission(
                codename="hrms.attendance.view",
                name="View attendance",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.attendance.manage",
                name="Manage attendance",
                is_active=False,
            ),

            # Leave
            PluginPermission(
                codename="hrms.leave.view",
                name="View leave records",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.leave.apply",
                name="Apply for leave",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.leave.approve",
                name="Approve leave requests",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.leave.manage",
                name="Manage leave settings",
                is_active=False,
            ),

            # Shifts
            PluginPermission(
                codename="hrms.shifts.view",
                name="View shifts",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.shifts.manage",
                name="Manage shifts",
                is_active=False,
            ),

            # Payroll
            PluginPermission(
                codename="hrms.payroll.view",
                name="View payroll",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.payroll.manage",
                name="Manage payroll",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.payroll.process",
                name="Process payroll",
                is_active=False,
            ),
            PluginPermission(
                codename="hrms.payroll.finalize",
                name="Finalize payroll",
                is_active=False,
            ),
        ),
    )

    def register(self, registry):
        registry.register_plugin(self.manifest)


plugin = HRMSPlugin()
