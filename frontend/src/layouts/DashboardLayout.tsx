
import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../contexts/AuthContext";
import { usePermissions } from "../contexts/PermissionContext";
import ProfileDropdown from "../components/ProfileDropdown";
import { getAvailableModules } from "../api/companyModules";

import type { AvailableModule } from "../types/companyModules";

function formatModuleName(moduleKey: string): string {
  return moduleKey
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export default function DashboardLayout() {
  const { activeCompany } = useAuth();

  const {
    loading: permissionsLoading,
    hasPermission,
  } = usePermissions();

  const [modules, setModules] = useState<AvailableModule[]>([]);
  const [modulesLoading, setModulesLoading] = useState(true);

  useEffect(() => {
    let active = true;
    let requestId = 0;

    async function loadEnabledModules() {
      const currentRequestId = ++requestId;

      if (!activeCompany?.id) {
        setModules([]);
        setModulesLoading(false);
        return;
      }

      try {
        const result = await getAvailableModules();

        if (!active || currentRequestId !== requestId) {
          return;
        }

        setModules(
          result.filter(
            (module) =>
              module.installation_status === "installed" &&
              module.is_enabled === true &&
              module.can_access === true,
          ),
        );
      } catch (error) {
        console.error("Failed to load enabled modules:", error);

        if (active && currentRequestId === requestId) {
          setModules([]);
        }
      } finally {
        if (active && currentRequestId === requestId) {
          setModulesLoading(false);
        }
      }
    }

    setModulesLoading(true);
    void loadEnabledModules();

    // Refresh the sidebar whenever a company module changes.
    const handleModulesUpdated = () => {
      void loadEnabledModules();
    };

    window.addEventListener(
      "company-modules-updated",
      handleModulesUpdated,
    );

    return () => {
      active = false;

      window.removeEventListener(
        "company-modules-updated",
        handleModulesUpdated,
      );
    };
  }, [activeCompany?.id]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="brand-mark">P</div>
          <span>Pulse</span>
        </div>

        <div className="workspace-info">
          <small>WORKSPACE</small>
          <strong>{activeCompany?.name || "Select workspace"}</strong>
        </div>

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

              <NavLink to="/company-details">
                Company Details
              </NavLink>

              <NavLink to="/billing">
                Billing
              </NavLink>

              {!modulesLoading && modules.length > 0 && (
                <div className="sidebar-module-section">
                  <div className="sidebar-section-label">
                    WORKSPACE MODULES
                  </div>

                    {modules.map((module) => module.key === "hrms" ? (
                      <NavLink key={module.key} to="/hrms">HRMS</NavLink>
                    ) : (
                      <NavLink key={module.key} to={`/workspace-modules/${encodeURIComponent(module.key)}`}>
                        {formatModuleName(module.key)}
                      </NavLink>
                    ))}
                </div>
              )}
            </>
          )}
        </nav>

        <div className="sidebar-account">
          <NavLink to="/profile">
            <span className="sidebar-account-icon">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <circle cx="12" cy="8" r="3.5" />
                <path d="M5 20c.5-3.5 3.2-5.5 7-5.5s6.5 2 7 5.5" />
              </svg>
            </span>

            My Profile
          </NavLink>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <span>
            {activeCompany?.name || "Pulse Workspace"}
          </span>

          <ProfileDropdown />
        </header>

        <div className="content-area">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
