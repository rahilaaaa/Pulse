import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../contexts/AuthContext";
import { usePermissions } from "../contexts/PermissionContext";

export default function DashboardLayout() {
  const navigate = useNavigate();

  const { user, activeCompany, logout } = useAuth();

  const {
    loading: permissionsLoading,
    hasPermission,
  } = usePermissions();

  const handleLogout = async () => {
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch {
      // Authentication state remains managed by AuthContext.
    }
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        {/* Application branding */}
        <div className="sidebar-brand">
          <div className="brand-mark">P</div>
          <span>Pulse</span>
        </div>

        {/* Active company */}
        <div className="workspace-info">
          <small>WORKSPACE</small>
          <strong>{activeCompany?.name || "Select workspace"}</strong>
        </div>

        {/* Permission-based navigation */}
        <nav className="sidebar-nav">
          {!permissionsLoading && (
            <>
              {hasPermission("dashboard.view") && (
                <NavLink to="/dashboard">
                  Overview
                </NavLink>
              )}

              {hasPermission("modules.view") && (
                <NavLink to="/modules">
                  Modules
                </NavLink>
              )}

              {hasPermission("roles.view") && (
                <NavLink to="/roles">
                  Roles & Permissions
                </NavLink>
              )}

              {hasPermission("users.view") && (
                <NavLink to="/users">
                  Users
                </NavLink>
              )}
            </>
          )}
        </nav>

        {/* User information and logout */}
        <div className="sidebar-bottom">
          <div className="user-info">
            <strong>
              {user?.first_name} {user?.last_name}
            </strong>

            <small>{user?.email}</small>
          </div>

          <button
            type="button"
            className="logout-button"
            onClick={handleLogout}
          >
            Sign out
          </button>
        </div>
      </aside>

      {/* Main application content */}
      <main className="main-content">
        <header className="topbar">
          <span>
            {activeCompany?.name || "Pulse Workspace"}
          </span>

          <span>{user?.email}</span>
        </header>

        <div className="content-area">
          <Outlet />
        </div>
      </main>
    </div>
  );
}