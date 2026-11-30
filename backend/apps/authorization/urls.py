
from django.urls import path

from apps.authorization.views import (
    CompanyRoleDetailView,
    CompanyRoleListCreateView,
    PermissionListView,
    ReplaceCompanyRolePermissionsView,
)

app_name = "authorization"

urlpatterns = [
    path(
        "roles/",
        CompanyRoleListCreateView.as_view(),
        name="company-roles",
    ),
    path(
        "roles/<int:pk>/",
        CompanyRoleDetailView.as_view(),
        name="company-role-detail",
    ),
    path(
        "permissions/",
        PermissionListView.as_view(),
        name="permissions",
    ),
    path(
        "roles/<int:role_id>/permissions/",
        ReplaceCompanyRolePermissionsView.as_view(),
        name="replace-role-permissions",
    ),
]
