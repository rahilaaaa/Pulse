import { useEffect, useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { getAvailableModules } from "../api/companyModules";
import { useAuth } from "../contexts/AuthContext";
import { usePermissions } from "../contexts/PermissionContext";
import "./HrmsLayout.css";

const features = [
  { label: "Employees & organization", path: "/hrms/employees", permissions: ["hrms.employee.view"] },
  { label: "My attendance", path: "/hrms/attendance", permissions: ["hrms.attendance.view"] },
  { label: "Attendance management", path: "/hrms/attendance/manage", permissions: ["hrms.attendance.view", "hrms.attendance.manage"] },
  { label: "My leave", path: "/hrms/leave", permissions: ["hrms.leave.view"] },
  { label: "Leave & holidays", path: "/hrms/leave/manage", permissions: ["hrms.leave.view", "hrms.leave.manage"] },
];

export default function HrmsLayout() {
  const { activeCompany } = useAuth();
  const { hasAllPermissions, loading: permissionsLoading, error: permissionsError } = usePermissions();
  const companyId = activeCompany?.id;
  const [access, setAccess] = useState<{ companyId: number | undefined; allowed: boolean; error: boolean } | null>(null);

  useEffect(() => {
    let cancelled = false;
    let revision = 0;
    const load = async () => {
      const current = ++revision;
      setAccess(null);
      try {
        const modules = await getAvailableModules();
        if (!cancelled && revision === current) setAccess({ companyId, error: false, allowed: modules.some(module => module.key === "hrms" && module.installation_status === "installed" && module.is_enabled && module.can_access && module.status === "available") });
      } catch {
        if (!cancelled && revision === current) setAccess({ companyId, allowed: false, error: true });
      }
    };
    void load();
    window.addEventListener("company-modules-updated", load);
    return () => { cancelled = true; window.removeEventListener("company-modules-updated", load); };
  }, [companyId]);

  if (!access || access.companyId !== companyId || permissionsLoading) return <p role="status">Loading HRMS workspace…</p>;
  if (!access.allowed || permissionsError) return <div className="hrms-access-state" role="alert"><h1>HRMS</h1><p>{access.error || permissionsError ? "Unable to verify HRMS access. Please reload to try again." : "HRMS is unavailable for this workspace. Check installation, enablement, and subscription access."}</p><Link to="/modules">View modules</Link></div>;

  return <div className="hrms-workspace">
    <aside className="hrms-module-sidebar">
      <header><strong>HRMS</strong><span>People & workplace</span></header>
      <nav aria-label="HRMS features">
        <NavLink to="/hrms" end>Overview</NavLink>
        {features.filter(feature => hasAllPermissions(feature.permissions)).map(feature => <NavLink key={feature.path} to={feature.path} end={feature.path === "/hrms/attendance" || feature.path === "/hrms/leave"}>{feature.label}</NavLink>)}
      </nav>
    </aside>
    <div className="hrms-module-content" key={companyId}><Outlet /></div>
  </div>;
}
