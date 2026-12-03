import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getHrmsDashboard } from "../../api/hrms";
import type { HrmsDashboard } from "../../types/hrms";
import { usePermissions } from "../../contexts/PermissionContext";
import "./EmployeesPage.css";

export default function HrmsDashboardPage() {
  const { hasPermission } = usePermissions();
  const [dashboard, setDashboard] = useState<HrmsDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    void getHrmsDashboard()
      .then((data) => { if (mounted) setDashboard(data); })
      .catch(() => { if (mounted) setError("Unable to load the HRMS dashboard."); })
      .finally(() => { if (mounted) setLoading(false); });
    return () => { mounted = false; };
  }, []);

  if (loading) return <section className="hrms-page"><p>Loading HRMS dashboard...</p></section>;
  if (error) return <section className="hrms-page"><p className="hrms-error" role="alert">{error}</p></section>;
  if (!dashboard) return null;

  const { widgets } = dashboard;
  const attendance = widgets.attendance?.record;

  return (
    <section className="hrms-page">
      <div className="hrms-heading">
        <div><span className="hrms-eyebrow">HRMS</span><h1>Workspace</h1></div>
        <span>{dashboard.timezone}</span>
      </div>

      {widgets.hr && (
        <div className="hrms-card">
          <h2>HR overview</h2>
          <div className="hrms-profile">
            {widgets.hr.total_active_employees !== undefined && <p><strong>Active employees</strong>{widgets.hr.total_active_employees}</p>}
            {widgets.hr.present_employees !== undefined && <p><strong>Present today</strong>{widgets.hr.present_employees}</p>}
            {widgets.hr.incomplete_attendance !== undefined && <p><strong>Incomplete attendance</strong>{widgets.hr.incomplete_attendance}</p>}
            {widgets.hr.pending_leave_requests !== undefined && <p><strong>Pending leave requests</strong>{widgets.hr.pending_leave_requests}</p>}
          </div>
        </div>
      )}

      {widgets.profile && (
        <div className="hrms-card">
          <h2>{widgets.profile.name}</h2>
          <div className="hrms-profile">
            <p><strong>Employee ID</strong>{widgets.profile.employee_number}</p>
            <p><strong>Department</strong>{widgets.profile.department || "—"}</p>
            <p><strong>Designation</strong>{widgets.profile.designation || "—"}</p>
            <p><strong>Status</strong>{widgets.profile.employment_status}</p>
          </div>
          <div className="hrms-actions">
            <Link to={`/hrms/employees/${widgets.profile.id}`}>My profile</Link>
            {hasPermission("hrms.attendance.view") && <Link to="/hrms/attendance">My attendance</Link>}
            {hasPermission("hrms.leave.view") && <Link to="/hrms/leave">My leaves</Link>}
          </div>
        </div>
      )}

      {widgets.attendance && hasPermission("hrms.attendance.view") && (
        <div className="hrms-card">
          <h2>Today's attendance</h2>
          <p>{attendance ? `${attendance.status} · ${attendance.check_in_at ? new Date(attendance.check_in_at).toLocaleTimeString() : "Not checked in"}` : "Not checked in"}</p>
          <Link to="/hrms/attendance">Open attendance</Link>
        </div>
      )}

      {widgets.leave && hasPermission("hrms.leave.view") && (
        <div className="hrms-card">
          <h2>Leave balances</h2>
          <table><thead><tr><th>Type</th><th>Available</th><th>Pending</th></tr></thead><tbody>
            {widgets.leave.balances.map((balance) => <tr key={balance.id}><td>{balance.leave_type_name}</td><td>{balance.available_days}</td><td>{balance.pending_days}</td></tr>)}
          </tbody></table>
          <Link to="/hrms/leave">Open leave</Link>
        </div>
      )}

      {widgets.holidays && hasPermission("hrms.holiday.view") && (
        <div className="hrms-card"><h2>Upcoming holidays</h2><ul>{widgets.holidays.map((holiday) => <li key={holiday.id}>{holiday.date} — {holiday.name}</li>)}</ul></div>
      )}
    </section>
  );
}
