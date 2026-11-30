
from pulse_plugin_sdk import PluginManifest, PluginPermission


class ProjectManagementPlugin:
    manifest = PluginManifest(
        key="project_management",
        name="Project Management",
        version="1.0.0",
        description="Project and task management",
        api_version="1.0",
        django_app_config=(
            "pulse_plugin_project_management.apps.ProjectManagementConfig"
        ),
        url_prefix="project-management",
        url_module="pulse_plugin_project_management.urls",
        permissions=(
            # Projects
            PluginPermission(
                codename="project_management.projects.view",
                name="View projects",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.projects.create",
                name="Create projects",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.projects.update",
                name="Update projects",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.projects.delete",
                name="Delete projects",
                is_active=False,
            ),

            # Tasks
            PluginPermission(
                codename="project_management.tasks.view",
                name="View tasks",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.tasks.create",
                name="Create tasks",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.tasks.update",
                name="Update tasks",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.tasks.delete",
                name="Delete tasks",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.tasks.assign",
                name="Assign tasks",
                is_active=False,
            ),

            # Milestones
            PluginPermission(
                codename="project_management.milestones.view",
                name="View milestones",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.milestones.manage",
                name="Manage milestones",
                is_active=False,
            ),

            # Timesheets
            PluginPermission(
                codename="project_management.timesheets.view",
                name="View timesheets",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.timesheets.create",
                name="Create timesheets",
                is_active=False,
            ),
            PluginPermission(
                codename="project_management.timesheets.approve",
                name="Approve timesheets",
                is_active=False,
            ),

            # Reports
            PluginPermission(
                codename="project_management.reports.view",
                name="View project reports",
                is_active=False,
            ),
        ),
    )

    def register(self, registry):
        registry.register_plugin(self.manifest)


plugin = ProjectManagementPlugin()
