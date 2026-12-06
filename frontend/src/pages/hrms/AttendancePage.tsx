import { useEffect, useState } from "react";
import { checkIn, checkOut, getMyAttendance } from "../../api/hrms";
import type { AttendanceRecord } from "../../types/hrms";
import "./EmployeesPage.css";

function formatDuration(seconds: number | null) { if (seconds === null) return "—"; return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`; }

export default function AttendancePage() {
  const [records, setRecords] = useState<AttendanceRecord[]>([]); const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  const messageFrom = (caught: unknown, fallback: string) => { const data = (caught as { response?: { data?: unknown } }).response?.data; if (!data || typeof data !== "object") return fallback; return Object.entries(data as Record<string, unknown>).map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ") || fallback; };
  const load = async () => { try { setRecords((await getMyAttendance()).results); } catch (caught) { setError(messageFrom(caught, "Unable to load attendance.")); } };
  useEffect(() => { void load(); }, []);
  const open = records.find((item) => item.status === "incomplete"); const today = records[0];
  const action = async (fn: typeof checkIn) => { setBusy(true); setError(""); try { await fn(); await load(); } catch (caught) { setError(messageFrom(caught, "The attendance action could not be completed.")); } finally { setBusy(false); } };
  return <section className="hrms-page"><div className="hrms-heading"><div><span className="hrms-eyebrow">HRMS</span><h1>My attendance</h1></div>{open ? <button className="hrms-primary" disabled={busy} onClick={() => void action(checkOut)}>Check out</button> : <button className="hrms-primary" disabled={busy} onClick={() => void action(checkIn)}>Check in</button>}</div>{error && <p className="hrms-error">{error}</p>}<div className="hrms-card hrms-profile"><p><strong>Today</strong>{today?.attendance_date || "No attendance yet"}</p><p><strong>Status</strong>{open ? "Incomplete" : today?.status || "Not checked in"}</p><p><strong>Check-in</strong>{today?.check_in_at ? new Date(today.check_in_at).toLocaleTimeString() : "—"}</p><p><strong>Check-out</strong>{today?.check_out_at ? new Date(today.check_out_at).toLocaleTimeString() : "—"}</p><p><strong>Worked duration</strong>{formatDuration(today?.worked_duration_seconds ?? null)}</p></div><div className="hrms-card"><h2>Attendance history</h2><table><thead><tr><th>Date</th><th>Check-in</th><th>Check-out</th><th>Duration</th><th>Status</th></tr></thead><tbody>{records.map((item) => <tr key={item.id}><td>{item.attendance_date}</td><td>{new Date(item.check_in_at).toLocaleString()}</td><td>{item.check_out_at ? new Date(item.check_out_at).toLocaleString() : "—"}</td><td>{formatDuration(item.worked_duration_seconds)}</td><td>{item.status}</td></tr>)}</tbody></table>{!records.length && <p className="hrms-empty">No attendance records yet.</p>}</div></section>;
}
