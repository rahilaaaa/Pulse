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
import { getCompanyMembers, updateCompanyMember } from "../api/memberships";
import { usePermissions } from "../contexts/PermissionContext";
import type { CompanyRole, Permission } from "../types/authorization";
import type { CompanyMember } from "../types/memberships";

import "./RolesPage.css";

type RoleTab = "permissions" | "members" | "description";

function getErrorMessage(error: unknown): string {
  if (typeof error === "object" && error !== null && "response" in error) {
    const data = (error as { response?: { data?: unknown } }).response?.data;

    if (typeof data === "string" && data.trim()) return data.trim();

    if (typeof data === "object" && data !== null) {
      const record = data as Record<string, unknown>;
      for (const key of ["detail", "message", "error", "name"]) {
        const value = record[key];
        if (typeof value === "string" && value.trim()) return value.trim();
        if (Array.isArray(value) && value.length) return String(value[0]);
      }
      for (const value of Object.values(record)) {
        if (typeof value === "string" && value.trim()) return value.trim();
        if (Array.isArray(value) && value.length) return String(value[0]);
      }
    }
  }

  return error instanceof Error && error.message
    ? error.message
    : "Something went wrong. Please try again.";
}

function formatCategory(key: string): string {
  return key
    .split(/[_-]/g)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function memberName(member: CompanyMember): string {
  return [member.first_name, member.last_name].filter(Boolean).join(" ") || member.email;
}

function initials(value: string): string {
  return value
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export default function RolesPage() {
  const { hasPermission, refreshPermissions } = usePermissions();

  const canViewRoles = hasPermission("roles.view");
  const canCreate = hasPermission("roles.create");
  const canUpdate = hasPermission("roles.update");
  const canDelete = hasPermission("roles.delete");
  const canViewPermissions = hasPermission("roles.permissions.view");
  const canUpdatePermissions = hasPermission("roles.permissions.update");
  const canAssignRoles = hasPermission("roles.assign");
  const canViewUsers = hasPermission("users.view");

  const canEditPermissions = canViewPermissions && canUpdatePermissions;
  const canManageRoleMembers = canViewUsers && canAssignRoles;

  const [roles, setRoles] = useState<CompanyRole[]>([]);
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [members, setMembers] = useState<CompanyMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [selectedRoleId, setSelectedRoleId] = useState<number | null>(null);
  const [view, setView] = useState<"overview" | "details">("overview");
  const [activeTab, setActiveTab] = useState<RoleTab>("permissions");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [editingRole, setEditingRole] = useState(false);
  const [roleName, setRoleName] = useState("");
  const [roleDescription, setRoleDescription] = useState("");
  const [selectedPermissionIds, setSelectedPermissionIds] = useState<number[]>([]);
  const [permissionSearch, setPermissionSearch] = useState("");
  const [expandedCategories, setExpandedCategories] = useState<string[]>([]);
  const [memberSearch, setMemberSearch] = useState("");
  const [memberToAdd, setMemberToAdd] = useState<number | null>(null);
  const [roleToDelete, setRoleToDelete] = useState<CompanyRole | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [roleData, permissionData, memberData] = await Promise.all([
        getCompanyRoles(),
        canViewPermissions ? getAvailablePermissions() : Promise.resolve([] as Permission[]),
        canViewUsers ? getCompanyMembers() : Promise.resolve([] as CompanyMember[]),
      ]);

      setRoles(roleData);
      setPermissions(permissionData);
      setMembers(memberData);
      setSelectedRoleId((current) =>
        current && roleData.some((role) => role.id === current)
          ? current
          : roleData[0]?.id ?? null,
      );
    } catch (loadError) {
      setError(getErrorMessage(loadError));
    } finally {
      setLoading(false);
    }
  }, [canViewPermissions, canViewUsers]);

  useEffect(() => {
    if (!canViewRoles) {
      setLoading(false);
      return;
    }
    void loadData();
  }, [canViewRoles, loadData]);

  const selectedRole = useMemo(
    () => roles.find((role) => role.id === selectedRoleId) ?? null,
    [roles, selectedRoleId],
  );

  useEffect(() => {
    if (!selectedRole) {
      setSelectedPermissionIds([]);
      setRoleName("");
      setRoleDescription("");
      setEditingRole(false);
      return;
    }

    setSelectedPermissionIds(selectedRole.permissions.map((permission) => permission.id));
    setRoleName(selectedRole.name);
    setRoleDescription(selectedRole.description ?? "");
    setEditingRole(false);
    setActiveTab("permissions");
  }, [selectedRole]);

  const groupedPermissions = useMemo(() => {
    const groups = new Map<string, { label: string; items: Permission[] }>();

    for (const permission of permissions) {
      const key = permission.category || permission.module_key || "other";
      const group = groups.get(key) ?? {
        label: permission.category_label || formatCategory(key),
        items: [],
      };
      group.items.push(permission);
      groups.set(key, group);
    }

    return [...groups.entries()].map(([key, value]) => ({ key, ...value }));
  }, [permissions]);

  const filteredGroups = useMemo(() => {
    const query = permissionSearch.trim().toLowerCase();
    if (!query) return groupedPermissions;

    return groupedPermissions
      .map((group) => ({
        ...group,
        items: group.items.filter((permission) =>
          [
            permission.name,
            permission.description,
            permission.codename,
            permission.module_key,
          ]
            .filter(Boolean)
            .some((value) => value.toLowerCase().includes(query)),
        ),
      }))
      .filter((group) => group.items.length > 0);
  }, [groupedPermissions, permissionSearch]);

  const assignedMembers = useMemo(() => {
    if (!selectedRole) return [];
    return members.filter(
      (member) =>
        member.status === "active" &&
        member.assigned_roles.some((role) => role.id === selectedRole.id),
    );
  }, [members, selectedRole]);

  const availableMembers = useMemo(() => {
    const query = memberSearch.trim().toLowerCase();
    return members.filter((member) => {
      if (member.status !== "active") return false;
      if (member.assigned_roles.some((assignedRole) =>
        roles.some((role) => role.id === assignedRole.id && role.is_protected),
      )) return false;
      if (member.assigned_roles.some((role) => role.id === selectedRole?.id)) return false;
      const searchable = `${member.first_name} ${member.last_name} ${member.email}`.toLowerCase();
      return !query || searchable.includes(query);
    });
  }, [members, memberSearch, selectedRole, roles]);

  const roleUserCount = (roleId: number) =>
    members.filter(
      (member) =>
        member.status === "active" &&
        member.assigned_roles.some((role) => role.id === roleId),
    ).length;

  const openRole = (role: CompanyRole) => {
    setSelectedRoleId(role.id);
    setView("details");
    setActiveTab("permissions");
    setError("");
    setSuccess("");
    setShowCreateForm(false);
  };

  const handleCreateRole = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canCreate || !roleName.trim()) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await createCompanyRole({
        name: roleName.trim(),
        description: roleDescription.trim(),
      });
      const updatedRoles = await getCompanyRoles();
      setRoles(updatedRoles);
      const created = updatedRoles.find((role) => role.name === roleName.trim());
      setSelectedRoleId(created?.id ?? updatedRoles[0]?.id ?? null);
      setShowCreateForm(false);
      setRoleName("");
      setRoleDescription("");
      setSuccess("Role created successfully.");
      if (created) setView("details");
    } catch (createError) {
      setError(getErrorMessage(createError));
    } finally {
      setSaving(false);
    }
  };

  const handleUpdateRole = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedRole || !canUpdate || selectedRole.is_system || !roleName.trim()) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updated = await updateCompanyRole(selectedRole.id, {
        name: roleName.trim(),
        description: roleDescription.trim(),
      });
      setRoles((current) => current.map((role) => role.id === updated.id ? updated : role));
      setEditingRole(false);
      setSuccess("Role details updated.");
    } catch (updateError) {
      setError(getErrorMessage(updateError));
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteRole = async () => {
    if (!roleToDelete || !canDelete || roleToDelete.is_system) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await deleteCompanyRole(roleToDelete.id);
      const updatedRoles = roles.filter((role) => role.id !== roleToDelete.id);
      setRoles(updatedRoles);
      setSelectedRoleId(updatedRoles[0]?.id ?? null);
      setRoleToDelete(null);
      setView("overview");
      setSuccess("Role deleted successfully.");
    } catch (deleteError) {
      setError(getErrorMessage(deleteError));
    } finally {
      setSaving(false);
    }
  };

  const togglePermission = (permissionId: number) => {
    if (!canEditPermissions || !selectedRole || selectedRole.is_system) return;
    setSelectedPermissionIds((current) =>
      current.includes(permissionId)
        ? current.filter((id) => id !== permissionId)
        : [...current, permissionId],
    );
  };

  const toggleCategory = (categoryPermissions: Permission[]) => {
    if (!canEditPermissions || !selectedRole || selectedRole.is_system) return;
    const ids = categoryPermissions.map((permission) => permission.id);
    const allSelected = ids.every((id) => selectedPermissionIds.includes(id));
    setSelectedPermissionIds((current) =>
      allSelected
        ? current.filter((id) => !ids.includes(id))
        : [...new Set([...current, ...ids])],
    );
  };

  const handleSavePermissions = async () => {
    if (!selectedRole || selectedRole.is_system || !canEditPermissions) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updated = await replaceRolePermissions(selectedRole.id, {
        permission_ids: selectedPermissionIds,
      });
      setRoles((current) => current.map((role) => role.id === updated.id ? updated : role));
      setSelectedPermissionIds(updated.permissions.map((permission) => permission.id));
      setSuccess("Permissions saved successfully.");
      await refreshPermissions();
    } catch (saveError) {
      setError(getErrorMessage(saveError));
    } finally {
      setSaving(false);
    }
  };

  const handleAddMember = async () => {
    if (!selectedRole || !memberToAdd || !canManageRoleMembers || selectedRole.is_protected) return;
    const member = members.find((item) => item.id === memberToAdd);
    if (!member) return;
    if (member.assigned_roles.some((assignedRole) =>
      roles.some((role) => role.id === assignedRole.id && role.is_protected),
    )) {
      setError("Members with a protected role cannot be changed here.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const existingRoleIds = member.assigned_roles
        .filter((role) => roles.some((availableRole) => availableRole.id === role.id))
        .map((role) => role.id);

      await updateCompanyMember(member.id, {
        role_ids: [...new Set([...existingRoleIds, selectedRole.id])],
      });
      setMemberToAdd(null);
      setMemberSearch("");
      const updatedMembers = await getCompanyMembers();
      setMembers(updatedMembers);
      setSuccess(`${memberName(member)} assigned to ${selectedRole.name}.`);
    } catch (assignError) {
      setError(getErrorMessage(assignError));
    } finally {
      setSaving(false);
    }
  };

  const handleRemoveMember = async (member: CompanyMember) => {
    if (!selectedRole || !canManageRoleMembers || selectedRole.is_protected) return;
    if (member.assigned_roles.some((role) =>
      roles.some((availableRole) => availableRole.id === role.id && availableRole.is_protected),
    )) {
      setError("This member has a protected role and cannot be changed here.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const remainingRoleIds = member.assigned_roles
        .filter((role) => role.id !== selectedRole.id)
        .filter((role) => roles.some((availableRole) => availableRole.id === role.id))
        .map((role) => role.id);

      await updateCompanyMember(member.id, { role_ids: remainingRoleIds });
      setMembers((current) =>
        current.map((item) =>
          item.id === member.id
            ? {
                ...item,
                assigned_roles: item.assigned_roles.filter((role) => role.id !== selectedRole.id),
              }
            : item,
        ),
      );
      setSuccess(`${memberName(member)} removed from ${selectedRole.name}.`);
    } catch (removeError) {
      setError(getErrorMessage(removeError));
    } finally {
      setSaving(false);
    }
  };

  if (!canViewRoles) {
    return (
      <section className="management-page roles-page">
        <div className="roles-empty-state">
          <h2>Access restricted</h2>
          <p>You do not have permission to view company roles.</p>
        </div>
      </section>
    );
  }

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <span>Loading roles and permissions...</span>
      </div>
    );
  }

  return (
    <section className="management-page roles-page">
      <header className="roles-page-header">
        <div>
          {view === "details" && (
            <button
              type="button"
              className="roles-back-link"
              onClick={() => {
                setView("overview");
                setEditingRole(false);
                setError("");
                setSuccess("");
              }}
            >
              ← Back to roles
            </button>
          )}
          <h1>{view === "overview" ? "Roles & Permissions" : selectedRole?.name ?? "Role details"}</h1>
          {/* <p>
            {view === "overview"
              ? "Manage company roles and control access across your workspace."
              : "Manage role permissions, assigned members and role information."}
          </p> */}
        </div>

        {view === "overview" && canCreate && (
          <button
            type="button"
            className="management-primary-button"
            onClick={() => {
              setRoleName("");
              setRoleDescription("");
              setShowCreateForm((current) => !current);
              setError("");
              setSuccess("");
            }}
          >
            + Create role
          </button>
        )}
      </header>

      {error && <div className="management-alert error" role="alert">{error}</div>}
      {success && <div className="management-alert success" role="status">{success}</div>}

      {showCreateForm && (
        <form className="roles-form-card" onSubmit={handleCreateRole}>
          <div className="roles-section-heading">
            <div>
              <h2>Create custom role</h2>
              <p>Create a role, then configure its permissions and members.</p>
            </div>
          </div>
          <div className="roles-form-grid">
            <label>
              Role name
              <input
                value={roleName}
                onChange={(event) => setRoleName(event.target.value)}
                maxLength={100}
                required
                placeholder="e.g. HR Manager"
              />
            </label>
            <label>
              Description
              <input
                value={roleDescription}
                onChange={(event) => setRoleDescription(event.target.value)}
                maxLength={500}
                placeholder="Describe this role's responsibilities"
              />
            </label>
          </div>
          <div className="roles-form-actions">
            <button type="button" className="management-secondary-button" onClick={() => setShowCreateForm(false)} disabled={saving}>
              Cancel
            </button>
            <button type="submit" className="management-primary-button" disabled={saving || !roleName.trim()}>
              {saving ? "Creating..." : "Create role"}
            </button>
          </div>
        </form>
      )}

      {view === "overview" ? (
        <>
          <div className="roles-overview-summary">
            <div className="roles-summary-item">
              <span className="roles-summary-icon">▦</span>
              <div><strong>{roles.length}</strong><span>Total roles</span></div>
            </div>
            <div className="roles-summary-item">
              <span className="roles-summary-icon">♙</span>
              <div><strong>{canViewUsers ? members.filter((member) => member.status === "active").length : "—"}</strong><span>Active members{!canViewUsers ? " · restricted" : ""}</span></div>
            </div>
            <div className="roles-summary-item">
              <span className="roles-summary-icon">✓</span>
              <div><strong>{roles.filter((role) => role.is_system).length}</strong><span>System roles</span></div>
            </div>
          </div>

          <div className="roles-section-heading roles-overview-heading">
            <div>
              <h2>Company roles</h2>
              {/* <p>Select a role to view its permissions and assigned members.</p> */}
            </div>
            <span>{roles.length} roles</span>
          </div>

          {roles.length === 0 ? (
            <div className="roles-empty-state">
              <h2>No roles found</h2>
              <p>Create a custom role to get started.</p>
            </div>
          ) : (
            <div className="roles-card-grid">
              {roles.map((role) => (
                <article className="roles-card" key={role.id}>
                  <div className="roles-card-top">
                    <span className="roles-card-icon">♙</span>
                    <div className="roles-card-badges">
                      {role.is_protected && <span className="roles-badge roles-badge-protected">Protected</span>}
                      {role.is_system && !role.is_protected && <span className="roles-badge">System role</span>}
                      {!role.is_system && <span className="roles-badge">Custom role</span>}
                    </div>
                  </div>
                  <h3>{role.name}</h3>
                  <p className="roles-card-description">{role.description || ""}</p>
                  <div className="roles-card-meta">
                    <span>♙ {canViewUsers ? roleUserCount(role.id) : "—"} members</span>
                    <span>▦ {canViewPermissions ? role.permissions.length : "—"} permissions</span>
                  </div>
                  <button type="button" className="roles-card-link" onClick={() => openRole(role)}>
                    View details <span aria-hidden="true">→</span>
                  </button>
                </article>
              ))}
            </div>
          )}
        </>
      ) : selectedRole ? (
        <div className="roles-detail-card">
          <div className="roles-detail-header">
            <div className="roles-detail-identity">
              <span className="roles-detail-icon">♙</span>
              <div>
                <div className="roles-detail-title">
                  <h2>{selectedRole.name}</h2>
                  {selectedRole.is_protected && <span className="roles-badge roles-badge-protected">Protected</span>}
                  {selectedRole.is_system && !selectedRole.is_protected && <span className="roles-badge">System role</span>}
                  {!selectedRole.is_system && <span className="roles-badge">Custom role</span>}
                </div>
                <p>{selectedRole.description || "No description provided."}</p>
              </div>
            </div>
            <div className="roles-detail-actions">
              {canUpdate && !selectedRole.is_system && (
                <button type="button" className="management-secondary-button" onClick={() => {
                  setEditingRole((current) => !current);
                  setRoleName(selectedRole.name);
                  setRoleDescription(selectedRole.description ?? "");
                }}>
                  {editingRole ? "Cancel edit" : "Edit role"}
                </button>
              )}
              {canDelete && !selectedRole.is_system && (
                <button type="button" className="management-secondary-button" onClick={() => setRoleToDelete(selectedRole)}>
                  Delete
                </button>
              )}
            </div>
          </div>

          {editingRole && (
            <form className="roles-edit-form" onSubmit={handleUpdateRole}>
              <label>
                Role name
                <input value={roleName} onChange={(event) => setRoleName(event.target.value)} maxLength={100} required />
              </label>
              <label>
                Description
                <input value={roleDescription} onChange={(event) => setRoleDescription(event.target.value)} maxLength={500} />
              </label>
              <div className="roles-form-actions">
                <button type="button" className="management-secondary-button" onClick={() => setEditingRole(false)} disabled={saving}>Cancel</button>
                <button type="submit" className="management-primary-button" disabled={saving}>{saving ? "Saving..." : "Save changes"}</button>
              </div>
            </form>
          )}

          <div className="roles-tabs" role="tablist" aria-label="Role details">
            <button type="button" role="tab" aria-selected={activeTab === "permissions"} className={activeTab === "permissions" ? "active" : ""} onClick={() => setActiveTab("permissions")}>
              Permissions
              {canViewPermissions && <span>{selectedRole.permissions.length}</span>}
            </button>
            <button type="button" role="tab" aria-selected={activeTab === "members"} className={activeTab === "members" ? "active" : ""} onClick={() => setActiveTab("members")}>
              Assigned Users
              {canViewUsers && <span>{assignedMembers.length}</span>}
            </button>
            <button type="button" role="tab" aria-selected={activeTab === "description"} className={activeTab === "description" ? "active" : ""} onClick={() => setActiveTab("description")}>
              Description
            </button>
          </div>

          {activeTab === "permissions" && (
            <div className="roles-tab-panel">
              {!canViewPermissions ? (
                <div className="roles-inline-notice">You do not have permission to view role permissions.</div>
              ) : (
                <>
                  <div className="roles-permission-toolbar">
                    <div>
                      <h3>Role permissions</h3>
                      <p>{selectedPermissionIds.length} selected of {permissions.length} available permissions</p>
                    </div>
                    <div className="roles-permission-actions">
                      <label className="roles-search">
                        <span aria-hidden="true">⌕</span>
                        <input value={permissionSearch} onChange={(event) => setPermissionSearch(event.target.value)} placeholder="Search permissions..." aria-label="Search permissions" />
                      </label>
                      {canEditPermissions && !selectedRole.is_system && (
                        <button type="button" className="management-secondary-button" onClick={() => setSelectedPermissionIds(
                          selectedPermissionIds.length === permissions.length ? [] : permissions.map((permission) => permission.id),
                        )}>
                          {selectedPermissionIds.length === permissions.length ? "Clear all" : "Select all"}
                        </button>
                      )}
                      {canEditPermissions && !selectedRole.is_system && (
                        <button type="button" className="management-primary-button" onClick={() => void handleSavePermissions()} disabled={saving}>
                          {saving ? "Saving..." : "Save permissions"}
                        </button>
                      )}
                    </div>
                  </div>

                  {selectedRole.is_system && (
                    <div className="roles-inline-notice">System role permissions are managed by the platform and cannot be changed here.</div>
                  )}
                  {!selectedRole.is_system && !canUpdatePermissions && (
                    <div className="roles-inline-notice">You have read-only access to these permissions.</div>
                  )}

                  {filteredGroups.length === 0 ? (
                    <div className="roles-empty-state"><p>No permissions match your search.</p></div>
                  ) : (
                    <div className="roles-permission-groups">
                      {filteredGroups.map((group) => {
                        const expanded = expandedCategories.includes(group.key) || permissionSearch.trim().length > 0;
                        const selectedCount = group.items.filter((permission) => selectedPermissionIds.includes(permission.id)).length;
                        const allSelected = group.items.length > 0 && selectedCount === group.items.length;
                        return (
                          <section className="roles-permission-category" key={group.key}>
                            <button type="button" className="roles-category-header" aria-expanded={expanded} onClick={() => setExpandedCategories((current) =>
                              current.includes(group.key) ? current.filter((key) => key !== group.key) : [...current, group.key],
                            )}>
                              <span className={`roles-chevron ${expanded ? "expanded" : ""}`}>›</span>
                              <span className="roles-category-title">{group.label}</span>
                              <span className="roles-category-count">{selectedCount} / {group.items.length}</span>
                            </button>
                            {expanded && (
                              <div className="roles-permission-grid">
                                {canEditPermissions && !selectedRole.is_system && !permissionSearch.trim() && (
                                  <button type="button" className="roles-category-select" onClick={() => toggleCategory(group.items)}>
                                    {allSelected ? "Deselect category" : "Select category"}
                                  </button>
                                )}
                                {group.items.map((permission) => (
                                  <label className="roles-permission-item" key={permission.id}>
                                    <input
                                      type="checkbox"
                                      checked={selectedPermissionIds.includes(permission.id)}
                                      disabled={!canEditPermissions || selectedRole.is_system || saving}
                                      onChange={() => togglePermission(permission.id)}
                                    />
                                    <span className="roles-permission-copy">
                                      <strong>{permission.name}</strong>
                                      <small>{permission.description || permission.codename}</small>
                                      <code>{permission.codename}</code>
                                    </span>
                                  </label>
                                ))}
                              </div>
                            )}
                          </section>
                        );
                      })}
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {activeTab === "members" && (
            <div className="roles-tab-panel">
              {!canViewUsers ? (
                <div className="roles-inline-notice">You do not have permission to view company members.</div>
              ) : (
                <>
                  <div className="roles-members-toolbar">
                    <div>
                      <h3>Assigned users</h3>
                      <p>{assignedMembers.length} active members have this role.</p>
                    </div>
                    {canManageRoleMembers && !selectedRole.is_protected && (
                      <div className="roles-add-member">
                        <label className="roles-search">
                          <span aria-hidden="true">⌕</span>
                          <input
                            value={memberSearch}
                            onChange={(event) => setMemberSearch(event.target.value)}
                            placeholder="Find a company member..."
                            aria-label="Find a company member"
                          />
                        </label>
                        <select aria-label="Select member to add" value={memberToAdd ?? ""} onChange={(event) => setMemberToAdd(event.target.value ? Number(event.target.value) : null)}>
                          <option value="">Select member</option>
                          {availableMembers.map((member) => (
                            <option key={member.id} value={member.id}>{memberName(member)} · {member.email}</option>
                          ))}
                        </select>
                        <button type="button" className="management-primary-button" onClick={() => void handleAddMember()} disabled={!memberToAdd || saving}>
                          {saving ? "Saving..." : "Add user"}
                        </button>
                      </div>
                    )}
                  </div>

                  {assignedMembers.length === 0 ? (
                    <div className="roles-empty-state"><p>No active members are assigned to this role.</p></div>
                  ) : (
                    <div className="roles-member-list">
                      {assignedMembers.map((member) => {
                        const hasProtectedRole = member.assigned_roles.some((assignedRole) =>
                          roles.some((role) => role.id === assignedRole.id && role.is_protected),
                        );
                        return (
                          <div className="roles-member-row" key={member.id}>
                            <span className="roles-member-avatar">{initials(memberName(member)) || "U"}</span>
                            <div className="roles-member-info">
                              <strong>{memberName(member)}</strong>
                              <small>{member.email}</small>
                            </div>
                            <div className="roles-member-role-tags">
                              {member.assigned_roles.map((role) => <span key={role.id}>{role.name}</span>)}
                            </div>
                            {canManageRoleMembers && !selectedRole.is_protected && (
                              <button
                                type="button"
                                className="roles-remove-member"
                                onClick={() => void handleRemoveMember(member)}
                                disabled={saving || hasProtectedRole}
                                title={hasProtectedRole ? "Members with a protected role cannot be changed here." : "Remove this role from the member"}
                              >
                                Remove
                              </button>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                  {!canAssignRoles && <div className="roles-inline-notice">You can view assigned users but do not have permission to change role assignments.</div>}
                  {selectedRole.is_protected && <div className="roles-inline-notice">The protected Company Admin role cannot be assigned or removed from this screen.</div>}
                </>
              )}
            </div>
          )}

          {activeTab === "description" && (
            <div className="roles-tab-panel roles-description-panel">
              <h3>Role description</h3>
              <p>{selectedRole.description || "No description has been added for this role."}</p>
              {!selectedRole.is_system && canUpdate && (
                <button type="button" className="management-secondary-button" onClick={() => {
                  setRoleName(selectedRole.name);
                  setRoleDescription(selectedRole.description ?? "");
                  setEditingRole(true);
                }}>
                  Edit description
                </button>
              )}
              <dl>
                <div><dt>Role type</dt><dd>{selectedRole.is_protected ? "Protected system role" : selectedRole.is_system ? "System role" : "Custom role"}</dd></div>
                <div><dt>Assigned members</dt><dd>{canViewUsers ? roleUserCount(selectedRole.id) : "Restricted"}</dd></div>
                <div><dt>Assigned permissions</dt><dd>{canViewPermissions ? selectedRole.permissions.length : "Restricted"}</dd></div>
                <div><dt>Role identifier</dt><dd>{selectedRole.slug}</dd></div>
              </dl>
            </div>
          )}
        </div>
      ) : (
        <div className="roles-empty-state"><p>Select a role from the overview.</p></div>
      )}

      {roleToDelete && (
        <div className="roles-modal-backdrop" role="presentation" onMouseDown={(event) => {
          if (event.target === event.currentTarget && !saving) setRoleToDelete(null);
        }}>
          <div className="roles-confirm-modal" role="alertdialog" aria-modal="true" aria-labelledby="roles-delete-title">
            <span className="roles-modal-symbol">!</span>
            <h2 id="roles-delete-title">Delete {roleToDelete.name}?</h2>
            <p>This will remove the custom role and its role assignments. This action cannot be undone.</p>
            <div className="roles-form-actions">
              <button type="button" className="management-secondary-button" onClick={() => setRoleToDelete(null)} disabled={saving}>Cancel</button>
              <button type="button" className="management-danger-button" onClick={() => void handleDeleteRole()} disabled={saving}>{saving ? "Deleting..." : "Delete role"}</button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
