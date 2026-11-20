
from django.core.exceptions import ValidationError
from django.db import transaction
from pulse_plugin_sdk import PluginManifest
from apps.authorization.models import (
    CompanyRole,
    Permission,
    RolePermission,
)

from apps.memberships.models import CompanyMembership, MembershipRole

from django.utils.text import slugify
from django.db.models.deletion import ProtectedError

from apps.invitations.models import InvitationRole

@transaction.atomic
def register_permissions(definitions):
    """
    Register trusted Pulse core permissions.

    Core registration cannot overwrite permissions owned by plugins.
    """

    registered = []

    for definition in definitions:
        codename = definition["codename"]

        if (
            definition["source"] != Permission.Source.CORE
            or definition["module_key"] != "core"
        ):
            raise ValidationError(
                f"Core registration cannot register '{codename}' "
                "with a non-core source or module."
            )

        permission, created = Permission.objects.get_or_create(
            codename=codename,
            defaults={
                "name": definition["name"],
                "description": definition.get("description", ""),
                "module_key": "core",
                "source": Permission.Source.CORE,
                "is_active": True,
            },
        )

        if not created:
            if (
                permission.source != Permission.Source.CORE
                or permission.module_key != "core"
            ):
                raise ValidationError(
                    f"Permission '{codename}' is already owned "
                    "by another source."
                )

            permission.name = definition["name"]
            permission.description = definition.get("description", "")
            permission.is_active = True

            permission.save(
                update_fields=[
                    "name",
                    "description",
                    "is_active",
                    "updated_at",
                ]
            )

        registered.append(permission)

    return registered


@transaction.atomic
def register_plugin_permissions(manifest: PluginManifest):
    """
    Register permissions declared by a validated plugin.

    A plugin can only register permissions in its own namespace.
    Existing permissions owned by another source cannot be overwritten.
    """

    registered = []

    for definition in manifest.permissions:
        codename = definition.codename

        if not codename.startswith(f"{manifest.key}."):
            raise ValidationError(
                f"Plugin '{manifest.key}' cannot register "
                f"permission '{codename}'."
            )

        permission, created = Permission.objects.get_or_create(
            codename=codename,
            defaults={
                "name": definition.name,
                "description": definition.description,
                "module_key": manifest.key,
                "source": Permission.Source.PLUGIN,
                "is_active": definition.is_active,
            },
        )

        if not created:
            if (
                permission.source != Permission.Source.PLUGIN
                or permission.module_key != manifest.key
            ):
                raise ValidationError(
                    f"Permission '{codename}' is already owned "
                    "by another source."
                )

            permission.name = definition.name
            permission.description = definition.description
            permission.is_active = definition.is_active

            permission.save(
                update_fields=[
                    "name",
                    "description",
                    "is_active",
                    "updated_at",
                ]
            )

        registered.append(permission)

    return registered




@transaction.atomic
def assign_permissions_to_role(*, role, permission_ids):
    """
    Assign active permissions to a company-specific role.

    Protected roles cannot be modified through ordinary services.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Permissions cannot be modified for protected roles."
        )

    permission_ids = list(permission_ids)

    if any(
        isinstance(permission_id, bool)
        or not isinstance(permission_id, int)
        or permission_id <= 0
        for permission_id in permission_ids
    ):
        raise ValidationError(
            "Permission IDs must be valid positive integers."
        )

    if len(permission_ids) != len(set(permission_ids)):
        raise ValidationError("Duplicate permission IDs are not allowed.")

    if not permission_ids:
        return []

    permissions = list(
        Permission.objects
        .select_for_update()
        .filter(pk__in=permission_ids)
    )

    if len(permissions) != len(permission_ids):
        raise ValidationError(
            "One or more selected permissions do not exist."
        )

    inactive_permissions = [
        permission.codename
        for permission in permissions
        if not permission.is_active
    ]

    if inactive_permissions:
        raise ValidationError(
            "Inactive permissions cannot be assigned: "
            + ", ".join(sorted(inactive_permissions))
        )

    assigned = []

    for permission in permissions:
        role_permission, created = RolePermission.objects.get_or_create(
            role=locked_role,
            permission=permission,
        )

        if created:
            assigned.append(role_permission)

    return assigned



@transaction.atomic
def remove_permissions_from_role(*, role, permission_ids):
    """
    Remove permissions from a company-specific role.

    Protected roles cannot be modified through ordinary services.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Permissions cannot be modified for protected roles."
        )

    permission_ids = list(permission_ids)

    if any(
        isinstance(permission_id, bool)
        or not isinstance(permission_id, int)
        or permission_id <= 0
        for permission_id in permission_ids
    ):
        raise ValidationError(
            "Permission IDs must be valid positive integers."
        )

    if len(permission_ids) != len(set(permission_ids)):
        raise ValidationError("Duplicate permission IDs are not allowed.")

    if not permission_ids:
        return 0

    deleted_count, _ = RolePermission.objects.filter(
        role=locked_role,
        permission_id__in=permission_ids,
    ).delete()

    return deleted_count



@transaction.atomic
def update_company_role(*, role, name=None, description=None):
    """
    Update a company role.

    Protected roles cannot be modified.
    Non-protected system roles may be updated.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Protected roles cannot be modified."
        )

    update_fields = []

    if name is not None:
        if not isinstance(name, str):
            raise ValidationError("Role name must be a string.")

        name = name.strip()

        if not name:
            raise ValidationError("Role name cannot be empty.")

        if len(name) > 100:
            raise ValidationError(
                "Role name cannot exceed 100 characters."
            )

        new_slug = slugify(name)

        if not new_slug:
            raise ValidationError(
                "Role name must contain valid characters."
            )

        duplicate = CompanyRole.objects.filter(
            company_id=locked_role.company_id,
            slug=new_slug,
        ).exclude(
            pk=locked_role.pk,
        ).exists()

        if duplicate:
            raise ValidationError(
                "A role with this name already exists."
            )

        locked_role.name = name
        locked_role.slug = new_slug
        update_fields.extend(["name", "slug"])

    if description is not None:
        if not isinstance(description, str):
            raise ValidationError(
                "Role description must be a string."
            )

        locked_role.description = description
        update_fields.append("description")

    if update_fields:
        update_fields.append("updated_at")
        locked_role.save(update_fields=update_fields)

    return locked_role


@transaction.atomic
def replace_role_permissions(*, role, permission_ids):
    """
    Replace all permissions assigned to a non-protected role.

    Only active permissions can be assigned.
    An empty permission list removes all existing permissions.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Permissions cannot be modified for protected roles."
        )

    if permission_ids is None:
        raise ValidationError(
            "Permission IDs must be provided."
        )

    permission_ids = list(permission_ids)

    if any(
        isinstance(permission_id, bool)
        or not isinstance(permission_id, int)
        or permission_id <= 0
        for permission_id in permission_ids
    ):
        raise ValidationError(
            "Permission IDs must be valid positive integers."
        )

    if len(permission_ids) != len(set(permission_ids)):
        raise ValidationError(
            "Duplicate permission IDs are not allowed."
        )

    permissions = list(
        Permission.objects
        .select_for_update()
        .filter(pk__in=permission_ids)
    )

    if len(permissions) != len(permission_ids):
        raise ValidationError(
            "One or more selected permissions do not exist."
        )

    inactive_permissions = [
        permission.codename
        for permission in permissions
        if not permission.is_active
    ]

    if inactive_permissions:
        raise ValidationError(
            "Inactive permissions cannot be assigned: "
            + ", ".join(sorted(inactive_permissions))
        )

    # Remove permissions that are no longer selected.
    RolePermission.objects.filter(
        role=locked_role,
    ).exclude(
        permission_id__in=permission_ids,
    ).delete()

    # Add newly selected permissions.
    existing_ids = set(
        RolePermission.objects.filter(
            role=locked_role,
        ).values_list(
            "permission_id",
            flat=True,
        )
    )

    new_permissions = [
        RolePermission(
            role=locked_role,
            permission=permission,
        )
        for permission in permissions
        if permission.pk not in existing_ids
    ]

    RolePermission.objects.bulk_create(new_permissions)

    return list(
        RolePermission.objects
        .filter(role=locked_role)
        .select_related("permission")
        .order_by("permission__module_key", "permission__codename")
    )


@transaction.atomic
def delete_company_role(*, role):
    """
    Delete an unused custom role.

    Protected and system roles cannot be deleted.
    Roles assigned to memberships or invitations cannot be deleted.
    """
    locked_role = (
        CompanyRole.objects
        .select_for_update()
        .get(pk=role.pk)
    )

    if locked_role.is_protected:
        raise ValidationError(
            "Protected roles cannot be deleted."
        )

    if locked_role.is_system:
        raise ValidationError(
            "System roles cannot be deleted."
        )

    if MembershipRole.objects.filter(
        role=locked_role,
    ).exists():
        raise ValidationError(
            "This role is assigned to company members. "
            "Reassign those members before deleting it."
        )

    if InvitationRole.objects.filter(
        role=locked_role,
    ).exists():
        raise ValidationError(
            "This role is assigned to pending invitations. "
            "Update those invitations before deleting it."
        )

    try:
        # Use a savepoint so a concurrent assignment protected
        # by the database does not leave the outer transaction broken.
        with transaction.atomic():
            locked_role.delete()
    except ProtectedError as exc:
        raise ValidationError(
            "This role is still referenced and cannot be deleted."
        ) from exc

    return True


@transaction.atomic
def replace_membership_roles(*, membership, role_ids):
    """
    Replace all role assignments for a company membership.

    Security rules:
    - Roles must belong to the membership's company.
    - Protected roles cannot be assigned through this service.
    - Memberships holding protected roles cannot be modified.
    - All changes happen atomically.
    """

    if role_ids is None:
        raise ValidationError("Role IDs must be provided.")

    role_ids = list(role_ids)

    if any(
        isinstance(role_id, bool)
        or not isinstance(role_id, int)
        or role_id <= 0
        for role_id in role_ids
    ):
        raise ValidationError("Role IDs must be valid positive integers.")

    requested_ids = set(role_ids)

    # Lock the membership to prevent concurrent role modifications.
    locked_membership = (
        CompanyMembership.objects
        .select_for_update()
        .get(pk=membership.pk)
    )

    # Lock current assignments and inspect their protection status.
    current_assignments = list(
        MembershipRole.objects
        .select_for_update()
        .select_related("role")
        .filter(membership=locked_membership)
    )

    if any(assignment.role.is_protected for assignment in current_assignments):
        raise ValidationError(
            "Memberships holding protected roles cannot be modified "
            "through ordinary membership management."
        )

    # Fetch only roles belonging to this membership's company.
    selected_roles = list(
        CompanyRole.objects
        .select_for_update()
        .filter(
            pk__in=requested_ids,
            company_id=locked_membership.company_id,
        )
    )

    if len(selected_roles) != len(requested_ids):
        raise ValidationError(
            "One or more selected roles do not exist in this company."
        )

    if any(role.is_protected for role in selected_roles):
        raise ValidationError(
            "Protected roles cannot be assigned through ordinary "
            "membership management."
        )

    existing_ids = {
        assignment.role_id
        for assignment in current_assignments
    }

    # Remove roles that are no longer selected.
    MembershipRole.objects.filter(
        membership=locked_membership,
    ).exclude(
        role_id__in=requested_ids,
    ).delete()

    # Add newly selected roles.
    new_ids = requested_ids - existing_ids

    MembershipRole.objects.bulk_create(
        [
            MembershipRole(
                membership=locked_membership,
                role_id=role_id,
            )
            for role_id in new_ids
        ]
    )

    return list(
        MembershipRole.objects
        .filter(membership=locked_membership)
        .select_related("role")
        .order_by("role__name")
    )
