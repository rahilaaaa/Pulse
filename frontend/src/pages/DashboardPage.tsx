
import { useEffect, useState } from "react";

import HrmsDashboardPage from "./hrms/HrmsDashboardPage";
import { usePermissions } from "../contexts/PermissionContext";
import { getAvailableModules, getCompanyModules } from "../api/companyModules";
import { getCompanyInvitations } from "../api/invitations";
import { getCompanyMembers } from "../api/memberships";
import { useAuth } from "../contexts/AuthContext";

import type { CompanyModule } from "../types/companyModules";
import type { CompanyInvitation } from "../types/invitations";
import type { CompanyMember } from "../types/memberships";

const moduleNames: Record<string, string> = {
  hrms: "Human Resource Management",
  project_management: "Project Management",
};

const moduleDescriptions: Record<string, string> = {
  hrms: "Manage employees, attendance, leave and HR operations.",
  project_management: "Manage projects, tasks and team activities.",
};

function formatModuleName(moduleKey: string): string {
  return (
    moduleNames[moduleKey] ??
    moduleKey.replaceAll("_", " ").replace(/\b\w/g, (char) =>
      char.toUpperCase(),
    )
  );
}

export default function DashboardPage() {
  const { activeCompany } = useAuth();
  const { permissions } = usePermissions();
  return <CompanyDashboard key={`${activeCompany?.id}:${permissions.join("|")}`} />;
}

function CompanyDashboard() {
  const { user, activeCompany } = useAuth();

  const { hasPermission, loading: permissionsLoading } = usePermissions();
  const canViewUsers = hasPermission("users.view");
  const canViewModules = hasPermission("modules.view");
  const [hrmsAvailable, setHrmsAvailable] = useState(false);
  const [moduleRevision, setModuleRevision] = useState(0);
  useEffect(() => {
    const refresh = () => { setHrmsAvailable(false); setModuleRevision(value => value + 1); };
    window.addEventListener("company-modules-updated", refresh);
    return () => window.removeEventListener("company-modules-updated", refresh);
  }, []);
  const [modules, setModules] = useState<CompanyModule[]>([]);
  const [members, setMembers] = useState<CompanyMember[]>([]);
  const [invitations, setInvitations] = useState<CompanyInvitation[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    if (permissionsLoading) return;
    void getAvailableModules().then(items => {
      if (mounted) setHrmsAvailable(items.some(item => item.key === "hrms" && item.installation_status === "installed" && item.is_enabled && item.can_access && item.status === "available"));
    }).catch(() => { if (mounted) setHrmsAvailable(false); });

    async function loadDashboard() {
      setLoading(true);
      setError("");

      try {
        const [moduleData, memberData, invitationData] =
          await Promise.all([
            canViewModules ? getCompanyModules() : Promise.resolve([]),
            canViewUsers ? getCompanyMembers() : Promise.resolve([]),
            canViewUsers ? getCompanyInvitations() : Promise.resolve([]),
          ]);

        if (!mounted) return;

        setModules(moduleData);
        setMembers(memberData);
        setInvitations(invitationData);
      } catch {
        if (mounted) {
          setError("Unable to load dashboard information.");
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    }

    void loadDashboard();

    return () => {
      mounted = false;
    };
  }, [activeCompany?.id, canViewUsers, canViewModules, permissionsLoading, moduleRevision]);

  const enabledModules = modules.filter(
    (module) =>
      module.status === "installed" &&
      module.is_enabled,
  );

  const totalUsers = members.filter(
    (member) => member.status !== "removed",
  ).length;

  const activeUsers = members.filter(
    (member) => member.status === "active",
  ).length;

  const pendingInvitations = invitations.filter(
    (invitation) => invitation.status === "pending",
  ).length;

  const summaryCards = [
    {
      title: "Total users",
      value: totalUsers,
      description: "Company members",
      icon: "users",
    },
    {
      title: "Active users",
      value: activeUsers,
      description: "Active memberships",
      icon: "user-check",
    },
    {
      title: "Pending invitations",
      value: pendingInvitations,
      description: "Awaiting acceptance",
      icon: "mail",
    },
    {
      title: "Enabled modules",
      value: enabledModules.length,
      description: "Currently active modules",
      icon: "blocks",
    },
  ].filter(card => card.icon === "blocks" ? canViewModules : canViewUsers);

  return (
    <section className="dashboard-page">
      <div className="page-heading dashboard-heading">
        <div>
          <h1>Dashboard</h1>

          <p>
            Welcome back, {user?.first_name || user?.email || "User"}.
            Here's an overview of your workspace.
          </p>

          {/* <p>last login: {" "}
            {user?.last_login ? new Date(user.last_login).toLocaleString() : "not available"}
          </p> */}
        </div>
      </div>

      <div className="dashboard-summary-grid">
        {summaryCards.map((card) => (
          <article
            className="dashboard-summary-card"
            key={card.title}
          >
            <div className="dashboard-summary-header">
              <span>{card.title}</span>

              <span
                className="dashboard-summary-icon"
                aria-hidden="true"
              >
                {card.icon === "users" && "♙"}
                {card.icon === "user-check" && "✓"}
                {card.icon === "mail" && "✉"}
                {card.icon === "blocks" && "▦"}
              </span>
            </div>

            <strong>{loading ? "—" : card.value}</strong>

            <p>{card.description}</p>
          </article>
        ))}
      </div>

      {error && (
        <div className="message error-message" role="alert">
          {error}
        </div>
      )}

      {hrmsAvailable && <HrmsDashboardPage key={activeCompany?.id} embedded />}

      {canViewModules && <div className="dashboard-section">
        <div className="dashboard-section-heading">
          <div>
            <h2>Your modules</h2>

            <p>
              Modules installed and enabled for your company.
            </p>
          </div>

          {!loading && !error && (
            <span className="dashboard-module-count">
              {enabledModules.length}{" "}
              {enabledModules.length === 1 ? "module" : "modules"}
            </span>
          )}
        </div>

        {loading && (
          <div className="dashboard-card dashboard-state">
            <p>Loading dashboard information...</p>
          </div>
        )}

        {!loading && !error && enabledModules.length === 0 && (
          <div className="dashboard-card dashboard-empty">
            <h3>No enabled modules</h3>

            <p>
              Your company has no enabled modules currently.
              Visit the Modules page to install or enable modules.
            </p>
          </div>
        )}

        {!loading && !error && enabledModules.length > 0 && (
          <div className="dashboard-modules-grid">
            {enabledModules.map((module) => (
              <article
                className="dashboard-module-card"
                key={module.module_key}
              >
                <div className="dashboard-module-header">
                  <div className="dashboard-module-icon">
                    {formatModuleName(module.module_key)
                      .charAt(0)
                      .toUpperCase()}
                  </div>

                  <span className="dashboard-module-status">
                    Active
                  </span>
                </div>

                <h3>{formatModuleName(module.module_key)}</h3>

                <p>
                  {moduleDescriptions[module.module_key] ??
                    "Access your company's module features and operations."}
                </p>

                <div className="dashboard-module-footer">
                  <span>Installed</span>

                  <span>
                    {module.installed_at
                      ? new Date(
                          module.installed_at,
                        ).toLocaleDateString()
                      : "—"}
                  </span>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>}
    </section>
  );
}
