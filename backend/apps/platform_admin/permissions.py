
from rest_framework.permissions import BasePermission


PLATFORM_ADMIN_GROUP = "Platform Admin"


class IsPlatformAdmin(BasePermission):
    """
    Allows access only to active users assigned to the
    dedicated Platform Admin Django group.
    """

    message = "You do not have Platform Admin access."

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if not user.is_active:
            return False

        return user.groups.filter(
            name=PLATFORM_ADMIN_GROUP
        ).exists()
