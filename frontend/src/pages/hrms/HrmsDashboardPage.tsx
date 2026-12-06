import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { checkIn, checkOut, getHrmsDashboard } from "../../api/hrms";
import type { HrmsDashboard, HrmsSummary } from "../../types/hrms";
import { useAuth } from "../../contexts/AuthContext";
import { usePermissions } from "../../contexts/PermissionContext";
import "./EmployeesPage.css";

function SummaryCard({ title, summary }: { title: string; summary: HrmsSummary }) {
  const metrics: Array<[keyof HrmsSummary, string]> = [
    ["total_active_employees", "Active employees"], ["present_employees", "Checked in today"],
    ["incomplete_attendance", "Open sessions started today"], ["pending_leave_requests", "Pending leave requests"],
    ["pending_leave_approvals", "Awaiting your approval"],
  ];
  return <div className="hrms-card"><h2>{title}</h2><div className="hrms-profile">
    {metrics.map(([key, label]) => summary[key] !== undefined && <p key={key}><strong>{label}</strong>{summary[key]}</p>)}
  </div>{summary.pending_leave_approvals !== undefined && <Link to="/hrms/leave/manage">Review leave requests</Link>}</div>;
}

export default function HrmsDashboardPage({ embedded = false }: { embedded?: boolean }) {
  const { activeCompany } = useAuth();
  const { permissions, loading: permissionsLoading } = usePermissions();
  const companyId = activeCompany?.id;
  const permissionKey = permissions.join("|");
  const [state, setState] = useState<{ companyId?: number; permissionKey: string; data: HrmsDashboard } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState(null); setError(""); setBusy(false);
    if (!companyId || permissionsLoading) return () => controller.abort();
    void getHrmsDashboard(controller.signal).then(data => {
      if (!controller.signal.aborted) {
        if (data.company_id !== companyId) throw new Error("Company changed");
        setState({ companyId, permissionKey, data });
      }
    }).catch(() => { if (!controller.signal.aborted) setError("Unable to load HRMS information. Access may have changed."); });
    return () => controller.abort();
  }, [companyId, permissionKey, permissionsLoading, revision]);

  async function recordAttendance(action: "in" | "out") {
    setBusy(true);
    try { await (action === "in" ? checkIn() : checkOut()); setRevision(value => value + 1); }
    catch { setError("Unable to record attendance. Refresh to check your current status."); }
    finally { setBusy(false); }
  }

  const dashboard = state?.companyId === companyId && state?.permissionKey === permissionKey ? state.data : null;
  if (error) return <div className="hrms-card" role="alert"><p>{error}</p><button onClick={() => setRevision(value => value + 1)}>Retry</button></div>;
  if (!dashboard || permissionsLoading) return <p role="status">Loading HRMS dashboard...</p>;
  const { widgets } = dashboard;
  const attendance = widgets.attendance?.record;
  return <section className="hrms-page">
    <div className="hrms-heading"><div><span className="hrms-eyebrow">HRMS</span>{embedded ? <h2>People & workplace</h2> : <h1>Workspace</h1>}</div><span>{dashboard.timezone}</span></div>
    {widgets.hr && <SummaryCard title="Company HR overview" summary={widgets.hr} />}
    {widgets.team && <SummaryCard title="My direct reports" summary={widgets.team} />}
    {widgets.profile && <div className="hrms-card"><h2>{widgets.profile.name}</h2><div className="hrms-profile">
      <p><strong>Employee ID</strong>{widgets.profile.employee_number}</p><p><strong>Department</strong>{widgets.profile.department || "—"}</p>
      <p><strong>Designation</strong>{widgets.profile.designation || "—"}</p><p><strong>Status</strong>{widgets.profile.employment_status}</p>
    </div><Link to={`/hrms/employees/${widgets.profile.id}`}>My profile</Link></div>}
    {widgets.attendance && <div className="hrms-card"><h2>My attendance</h2>
      <p>{attendance ? `${attendance.check_out_at ? "Checked out" : "Checked in"} · ${new Date(attendance.check_in_at).toLocaleString(undefined, { timeZone: dashboard.timezone })}` : "Not checked in today"}</p>
      <p>Completed session time for today: {Math.floor(widgets.attendance.worked_duration_seconds / 3600)}h {Math.floor(widgets.attendance.worked_duration_seconds % 3600 / 60)}m</p>
      <div className="hrms-actions">
        {widgets.attendance.can_check_in && <button disabled={busy} onClick={() => void recordAttendance("in")}>Check in</button>}
        {widgets.attendance.can_check_out && <button disabled={busy} onClick={() => void recordAttendance("out")}>Check out</button>}
        <Link to="/hrms/attendance">Attendance history</Link>
      </div>
    </div>}
    {widgets.leave && <div className="hrms-card"><h2>My leave</h2>
      {widgets.leave.balances.length ? <table><thead><tr><th>Type</th><th>Available</th><th>Pending</th></tr></thead><tbody>
        {widgets.leave.balances.map(balance => <tr key={balance.leave_type}><td>{balance.leave_type_name}</td><td>{balance.available_days}</td><td>{balance.pending_days}</td></tr>)}
      </tbody></table> : <p>No active leave types.</p>}
      <h3>Recent requests</h3>{widgets.leave.recent_requests.length ? <ul>{widgets.leave.recent_requests.map(request => <li key={request.id}>{request.leave_type_name}: {request.start_date} – {request.end_date} · {request.status}</li>)}</ul> : <p>No leave requests.</p>}
      <Link to="/hrms/leave">{widgets.leave.can_request ? "Apply for leave / view history" : "Leave history"}</Link>
    </div>}
    {widgets.holidays && <div className="hrms-card"><h2>Upcoming holidays</h2>{widgets.holidays.length ? <ul>{widgets.holidays.map(holiday => <li key={holiday.id}>{holiday.date} — {holiday.name}</li>)}</ul> : <p>No upcoming holidays.</p>}</div>}
    {!Object.keys(widgets).length && <div className="hrms-card"><p>No HRMS information is available for your current permissions and employee mapping.</p></div>}
  </section>;
}
