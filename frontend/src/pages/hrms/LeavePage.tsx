import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { cancelLeaveRequest, createLeaveRequest, getLeaveRequests, getLeaveTypes, getMyLeaveBalances } from "../../api/hrms";
import type { LeaveBalance, LeaveRequest, LeaveType } from "../../types/hrms";
import "./EmployeesPage.css";

export default function LeavePage() {
  const [types, setTypes] = useState<LeaveType[]>([]);
  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [requests, setRequests] = useState<LeaveRequest[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const messageFrom = (caught: unknown, fallback: string) => {
    const data = (caught as { response?: { data?: unknown } }).response?.data;
    if (!data || typeof data !== "object") return fallback;
    return Object.entries(data as Record<string, unknown>).map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ") || fallback;
  };
  const load = async () => {
    setError("");
    const [typesResult, balancesResult, requestsResult] = await Promise.allSettled([getLeaveTypes(), getMyLeaveBalances(), getLeaveRequests({ self: "true" })]);
    if (typesResult.status === "fulfilled") setTypes(typesResult.value);
    if (balancesResult.status === "fulfilled") setBalances(balancesResult.value);
    if (requestsResult.status === "fulfilled") setRequests(requestsResult.value.results);
    const failed = [balancesResult, requestsResult].find((result) => result.status === "rejected");
    if (failed?.status === "rejected") setError(messageFrom(failed.reason, "No employee profile is linked to this company user. Ask an HR manager to add you as an employee before applying for leave."));
  };
  useEffect(() => { void load(); }, []);
  const submit = async (event: FormEvent<HTMLFormElement>) => { event.preventDefault(); setBusy(true); setError(""); const data = new FormData(event.currentTarget); try { await createLeaveRequest({ leave_type_id: Number(data.get("leave_type_id")), start_date: data.get("start_date"), end_date: data.get("end_date"), is_half_day: data.get("is_half_day") === "on", half_day_period: data.get("half_day_period") || "", reason: data.get("reason") }); event.currentTarget.reset(); await load(); } catch (caught) { setError(messageFrom(caught, "Unable to submit leave request.")); } finally { setBusy(false); } };
  return <section className="hrms-page"><div className="hrms-heading"><div><span className="hrms-eyebrow">HRMS</span><h1>My leave</h1></div></div>{error && <p className="hrms-error">{error}</p>}<div className="hrms-card"><h2>Available balances</h2><table><thead><tr><th>Leave type</th><th>Allocated</th><th>Used</th><th>Pending</th><th>Available</th></tr></thead><tbody>{balances.map((item) => <tr key={item.id}><td>{item.leave_type_name}</td><td>{item.allocated_days}</td><td>{item.used_days}</td><td>{item.pending_days}</td><td>{item.available_days}</td></tr>)}</tbody></table>{!balances.length && <p className="hrms-empty">No leave balance is available yet.</p>}</div><div className="hrms-card"><h2>Apply for leave</h2><form className="hrms-form" onSubmit={submit}><label>Leave type<select name="leave_type_id" required><option value="">Select</option>{types.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><div className="hrms-two"><label>Start date<input name="start_date" type="date" required /></label><label>End date<input name="end_date" type="date" required /></label></div><label><input name="is_half_day" type="checkbox" /> Half day</label><select name="half_day_period"><option value="morning">Morning</option><option value="afternoon">Afternoon</option></select><label>Reason<textarea name="reason" required /></label><button className="hrms-primary" disabled={busy || !balances.length}>Submit request</button></form></div><div className="hrms-card"><h2>My requests</h2><table><thead><tr><th>Type</th><th>Dates</th><th>Duration</th><th>Status</th><th>Comment</th><th /></tr></thead><tbody>{requests.map((item) => <tr key={item.id}><td>{item.leave_type_name}</td><td>{item.start_date} – {item.end_date}</td><td>{item.duration}</td><td>{item.status}</td><td>{item.decision_comment || "—"}</td><td>{item.status === "pending" && <button onClick={() => void cancelLeaveRequest(item.id).then(load).catch((caught) => setError(messageFrom(caught, "Unable to cancel request.")))}>Cancel</button>}</td></tr>)}</tbody></table>{!requests.length && <p className="hrms-empty">No leave requests yet.</p>}</div></section>;
}
