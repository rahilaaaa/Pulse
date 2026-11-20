
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";

import {
  createCompanyRole,
  deleteCompanyRole,
  getAvailablePermissions,
  getCompanyRoles,
  replaceRolePermissions,
  updateCompanyRole,
} from "../api/authorization";

import { usePermissions } from "../contexts/PermissionContext";

import type {
  CompanyRole,
  Permission,
} from "../types/authorization";

function getErrorMessage(error: unknown): string {
  const responseData = (
    error as {
      response?: {
        data?: {
          detail?: string;
          name?: string;
          [key: string]: unknown;
        };
      };
    }
  )?.response?.data;

  if (!responseData) {
    return "Something went wrong. Please try again.";
  }

  if (typeof responseData.detail === "string") {
    return responseData.detail;
  }

  if (typeof responseData.name === "string") {
    return responseData.name;
  }

  const firstValue = Object.values(responseData).find(
    (value) =>
      typeof value === "string" ||
      (Array.isArray(value) && value.length > 0),
  );

  if (typeof firstValue === "string") return firstValue;

  if (Array.isArray(firstValue)) {
    return String(firstValue[0]);
  }

  return "Unable to complete the request.";
}

function formatModuleName(moduleKey: string): string {
  return moduleKey
    .split(/[_-]/g)
    .map(
      (part) => part.charAt(0).toUpperCase() + part.slice(1),
    )
    .join(" ");
}

export default function RolesPage() {
  const {
    hasPermission,
    refreshPermissions,
  } = usePermissions();

  const canCreate = hasPermission("roles.create");
  const canUpdate = hasPermission("roles.update");
  const canDelete = hasPermission("roles.delete");

  const [roles, setRoles] = useState<CompanyRole[]>([]);
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [selectedRoleId, setSelectedRoleId] = useState<number | null>(null);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [editingRole, setEditingRole] = useState(false);

  const [roleName, setRoleName] = useState("");
  const [roleDescription, setRoleDescription] = useState("");

  const [selectedPermissionIds, setSelectedPermissionIds] = useState<
    number[]
  >([]);

  const [roleToDelete, setRoleToDelete] =
    useState<CompanyRole | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [rolesResponse, permissionsResponse] = await Promise.all([
        getCompanyRoles(),
        getAvailablePermissions(),
      ]);

      setRoles(rolesResponse);
      setPermissions(permissionsResponse);

      setSelectedRoleId((current) => {
        if (
          current &&
          rolesResponse.some((role) => role.id === current)
        ) {
          return current;
        }

        return rolesResponse[0]?.id ?? null;
      });
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const selectedRole = useMemo(
    () =>
      roles.find((role) => role.id === selectedRoleId) ?? null,
    [roles, selectedRoleId],
  );

  const groupedPermissions = useMemo(() => {
    return permissions.reduce<Record<string, Permission[]>>(
      (groups, permission) => {
        const key = permission.module_key || "core";

        if (!groups[key]) {
          groups[key] = [];
        }

        groups[key].push(permission);

        return groups;
      },
      {},
    );
  }, [permissions]);

  useEffect(() => {
    if (!selectedRole) {
      setSelectedPermissionIds([]);
      setRoleName("");
      setRoleDescription("");
      setEditingRole(false);
      return;
    }

    setSelectedPermissionIds(
      selectedRole.permissions.map((permission) => permission.id),
    );

    setRoleName(selectedRole.name);
    setRoleDescription(selectedRole.description);
    setEditingRole(false);
  }, [selectedRole]);

  const handleCreateRole = async (event: FormEvent) => {
    event.preventDefault();

    if (!roleName.trim()) {
      setError("Enter a role name.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const createdRole = await createCompanyRole({
        name: roleName.trim(),
        description: roleDescription.trim(),
      });

      setRoles((current) =>
        [...current, createdRole].sort(
          (a, b) => a.name.localeCompare(b.name),
        ),
      );

      setSelectedRoleId(createdRole.id);
      setShowCreateForm(false);
      setRoleName("");
      setRoleDescription("");

      setSuccess("Custom role created successfully.");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const handleUpdateRole = async (event: FormEvent) => {
    event.preventDefault();

    if (!selectedRole || !roleName.trim()) {
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updatedRole = await updateCompanyRole(selectedRole.id, {
        name: roleName.trim(),
        description: roleDescription.trim(),
      });

      setRoles((current) =>
        current.map((role) =>
          role.id === updatedRole.id ? updatedRole : role,
        ),
      );

      setEditingRole(false);
      setSuccess("Role details updated successfully.");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteRole = async () => {
    if (
      !roleToDelete ||
      roleToDelete.is_system ||
      !canDelete
    ) {
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await deleteCompanyRole(roleToDelete.id);

      const remainingRoles = roles.filter(
        (role) => role.id !== roleToDelete.id,
      );

      setRoles(remainingRoles);
      setSelectedRoleId(remainingRoles[0]?.id ?? null);
      setRoleToDelete(null);

      setSuccess("Role deleted successfully.");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const handlePermissionToggle = (permissionId: number) => {
    setSelectedPermissionIds((current) =>
      current.includes(permissionId)
        ? current.filter((id) => id !== permissionId)
        : [...current, permissionId],
    );
  };

  const handleSavePermissions = async () => {
    if (
      !selectedRole ||
      selectedRole.is_system ||
      !canUpdate
    ) {
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updatedRole = await replaceRolePermissions(
        selectedRole.id,
        {
          permission_ids: selectedPermissionIds,
        },
      );

      setRoles((current) =>
        current.map((role) =>
          role.id === updatedRole.id ? updatedRole : role,
        ),
      );

      setSelectedPermissionIds(
        updatedRole.permissions.map((permission) => permission.id),
      );

      setSuccess("Role permissions updated successfully.");

      await refreshPermissions();
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const handleCancelEdit = () => {
    if (!selectedRole) return;

    setRoleName(selectedRole.name);
    setRoleDescription(selectedRole.description);
    setEditingRole(false);
  };

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <span>Loading roles and permissions...</span>
      </div>
    );
  }

  return (
    <section className="management-page">
      <div className="page-heading management-heading">
        <div>
          <h1>Roles & Permissions</h1>
          <p>
            Define roles and control what members can access in your company.
          </p>
        </div>

        {canCreate && (
          <button
            type="button"
            className="management-primary-button"
            onClick={() => {
              setError("");
              setSuccess("");
              setRoleName("");
              setRoleDescription("");
              setShowCreateForm(true);
              setEditingRole(false);
            }}
          >
            + Create role
          </button>
        )}
      </div>

      {error && (
        <div className="management-alert error">
          {error}
        </div>
      )}

      {success && (
        <div className="management-alert success">
          {success}
        </div>
      )}

      {showCreateForm && (
        <form
          className="management-form-card"
          onSubmit={handleCreateRole}
        >
          <div className="management-card-heading">
            <div>
              <h2>Create custom role</h2>
              <p>
                Create a role and configure its permissions afterward.
              </p>
            </div>
          </div>

          <label htmlFor="new-role-name">Role name</label>

          <input
            id="new-role-name"
            value={roleName}
            onChange={(event) => setRoleName(event.target.value)}
            maxLength={100}
            required
            placeholder="e.g. HR Manager"
          />

          <label htmlFor="new-role-description">
            Description
          </label>

          <textarea
            id="new-role-description"
            value={roleDescription}
            onChange={(event) =>
              setRoleDescription(event.target.value)
            }
            rows={3}
            placeholder="Describe the responsibilities of this role"
          />

          <div className="management-form-actions">
            <button
              type="button"
              className="management-secondary-button"
              onClick={() => setShowCreateForm(false)}
              disabled={saving}
            >
              Cancel
            </button>

            <button
              type="submit"
              className="management-primary-button"
              disabled={saving}
            >
              {saving ? "Creating..." : "Create role"}
            </button>
          </div>
        </form>
      )}

      <div className="roles-layout">
        <aside className="roles-list-panel">
          <div className="management-card-heading">
            <div>
              <h2>Company roles</h2>
              <p>{roles.length} roles</p>
            </div>
          </div>

          {roles.length === 0 ? (
            <div className="management-empty-state">
              No roles found.
            </div>
          ) : (
            <div className="roles-list">
              {roles.map((role) => (
                <button
                  key={role.id}
                  type="button"
                  className={`role-list-item ${
                    selectedRoleId === role.id ? "active" : ""
                  }`}
                  onClick={() => {
                    setSelectedRoleId(role.id);
                    setError("");
                    setSuccess("");
                    setShowCreateForm(false);
                  }}
                >
                  <span className="role-list-item-main">
                    <strong>{role.name}</strong>
                    <small>
                      {role.permissions.length} permissions
                    </small>
                  </span>

                  {role.is_protected && (
                    <span className="management-badge protected">
                      Protected
                    </span>
                  )}

                  {!role.is_protected && role.is_system && (
                    <span className="management-badge system">
                      System
                    </span>
                  )}
                </button>
              ))}
            </div>
          )}
        </aside>

        <div className="role-details-panel">
          {!selectedRole ? (
            <div className="management-empty-state">
              Select a role to view its details.
            </div>
          ) : (
            <>
              <div className="role-details-header">
                <div>
                  <div className="role-title-row">
                    <h2>{selectedRole.name}</h2>

                    {selectedRole.is_protected && (
                      <span className="management-badge protected">
                        Protected
                      </span>
                    )}

                    {selectedRole.is_system &&
                      !selectedRole.is_protected && (
                        <span className="management-badge system">
                          System role
                        </span>
                      )}
                  </div>

                  <p>
                    {selectedRole.description ||
                      "No description provided."}
                  </p>
                </div>

                {!selectedRole.is_system && (
                  <div className="role-action-buttons">
                    {canUpdate && (
                      <button
                        type="button"
                        className="management-secondary-button"
                        onClick={() => {
                          setEditingRole((current) => !current);
                          setRoleName(selectedRole.name);
                          setRoleDescription(selectedRole.description);
                        }}
                        disabled={saving}
                      >
                        {editingRole ? "Cancel edit" : "Edit role"}
                      </button>
                    )}

                    {canDelete && (
                      <button
                        type="button"
                        className="management-delete-button"
                        onClick={() => setRoleToDelete(selectedRole)}
                        disabled={saving}
                      >
                        Delete
                      </button>
                    )}
                  </div>
                )}
              </div>

              {editingRole && (
                <form
                  className="management-inline-form"
                  onSubmit={handleUpdateRole}
                >
                  <label htmlFor="edit-role-name">
                    Role name
                  </label>

                  <input
                    id="edit-role-name"
                    value={roleName}
                    onChange={(event) =>
                      setRoleName(event.target.value)
                    }
                    maxLength={100}
                    required
                  />

                  <label htmlFor="edit-role-description">
                    Description
                  </label>

                  <textarea
                    id="edit-role-description"
                    value={roleDescription}
                    onChange={(event) =>
                      setRoleDescription(event.target.value)
                    }
                    rows={3}
                  />

                  <div className="management-form-actions">
                    <button
                      type="button"
                      className="management-secondary-button"
                      onClick={handleCancelEdit}
                      disabled={saving}
                    >
                      Cancel
                    </button>

                    <button
                      type="submit"
                      className="management-primary-button"
                      disabled={saving}
                    >
                      {saving ? "Saving..." : "Save details"}
                    </button>
                  </div>
                </form>
              )}

              <div className="permissions-heading">
                <div>
                  <h3>Permissions</h3>
                  <p>
                    {selectedRole.permissions.length} permissions assigned
                  </p>
                </div>

                {!selectedRole.is_system && canUpdate && (
                  <button
                    type="button"
                    className="management-primary-button"
                    onClick={() => void handleSavePermissions()}
                    disabled={saving}
                  >
                    {saving ? "Saving..." : "Save permissions"}
                  </button>
                )}
              </div>

              {selectedRole.is_system && (
                <div className="management-info">
                  System role permissions are managed by the platform
                  and cannot be changed here.
                </div>
              )}

              {Object.keys(groupedPermissions).length === 0 ? (
                <div className="management-empty-state">
                  No active permissions are available.
                </div>
              ) : (
                <div className="permission-groups">
                  {Object.entries(groupedPermissions).map(
                    ([moduleKey, modulePermissions]) => (
                      <section
                        className="permission-group"
                        key={moduleKey}
                      >
                        <div className="permission-group-heading">
                          <h4>{formatModuleName(moduleKey)}</h4>

                          <span>
                            {
                              modulePermissions.filter((permission) =>
                                selectedPermissionIds.includes(
                                  permission.id,
                                ),
                              ).length
                            }{" "}
                            / {modulePermissions.length}
                          </span>
                        </div>

                        <div className="permission-options">
                          {modulePermissions.map((permission) => {
                            const checked =
                              selectedPermissionIds.includes(
                                permission.id,
                              );

                            return (
                              <label
                                className="permission-option"
                                key={permission.id}
                              >
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  disabled={
                                    selectedRole.is_system ||
                                    !canUpdate ||
                                    saving
                                  }
                                  onChange={() =>
                                    handlePermissionToggle(permission.id)
                                  }
                                />

                                <span>
                                  <strong>{permission.name}</strong>

                                  <small>
                                    {permission.description ||
                                      permission.codename}
                                  </small>

                                  <small className="permission-codename">
                                    {permission.codename}
                                  </small>
                                </span>
                              </label>
                            );
                          })}
                        </div>
                      </section>
                    ),
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {roleToDelete && (
        <div
          className="confirm-modal-overlay"
          onMouseDown={(event) => {
            if (
              event.target === event.currentTarget &&
              !saving
            ) {
              setRoleToDelete(null);
            }
          }}
        >
          <div
            className="confirm-modal"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="delete-role-title"
            aria-describedby="delete-role-description"
          >
            <div className="confirm-modal-icon">
              <span>?</span>
            </div>

            <div className="confirm-modal-content">
              <h2 id="delete-role-title">
                Delete role?
              </h2>

              <p id="delete-role-description">
                Are you sure you want to delete{" "}
                <strong>{roleToDelete.name}</strong>?
                This action cannot be undone.
              </p>
            </div>

            <div className="confirm-modal-actions">
              <button
                type="button"
                className="confirm-modal-cancel"
                onClick={() => setRoleToDelete(null)}
                disabled={saving}
              >
                Cancel
              </button>

              <button
                type="button"
                className="confirm-modal-delete"
                onClick={() => void handleDeleteRole()}
                disabled={saving}
              >
                {saving ? "Deleting..." : "Delete role"}
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
