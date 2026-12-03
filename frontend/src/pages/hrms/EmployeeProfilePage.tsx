import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { getEmployee, updateEmployee } from "../../api/hrms";
import type { HrmsEmployee } from "../../types/hrms";
import "./EmployeesPage.css";

export default function EmployeeProfilePage() {
  const { id } = useParams();
  const [employee, setEmployee] = useState<HrmsEmployee | null>(null);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { if (id) void getEmployee(Number(id)).then(setEmployee).catch(() => setEmployee(null)); }, [id]);
  if (!employee) return <section className="hrms-page"><p>Employee not found.</p></section>;

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    try {
      const updated = await updateEmployee(employee.id, { employee_number: data.get("employee_number"), joining_date: data.get("joining_date"), employment_status: data.get("employment_status") });
      setEmployee(updated); setEditing(false);
    } catch { setError("Unable to update employee."); }
  };

  return <section className="hrms-page"><Link to="/hrms/employees">← Employees</Link><div className="hrms-heading"><div><span className="hrms-eyebrow">EMPLOYEE PROFILE</span><h1>{employee.first_name} {employee.last_name}</h1></div><button className="hrms-primary" onClick={() => setEditing(true)}>Edit details</button></div>{error && <p className="hrms-error">{error}</p>}<div className="hrms-card hrms-profile"><p><strong>Employee ID</strong>{employee.employee_number}</p><p><strong>Email</strong>{employee.email || "No platform access"}</p><p><strong>Department</strong>{employee.department_name || "—"}</p><p><strong>Designation</strong>{employee.designation_name || "—"}</p><p><strong>Joining date</strong>{employee.joining_date}</p><p><strong>Reporting manager</strong>{employee.reporting_manager_name || "—"}</p></div>{editing && <div className="hrms-modal"><form className="hrms-form" onSubmit={save}><h2>Edit employment details</h2><label>Employee number<input name="employee_number" defaultValue={employee.employee_number} required /></label><label>Joining date<input name="joining_date" type="date" defaultValue={employee.joining_date} required /></label><label>Status<select name="employment_status" defaultValue={employee.employment_status}><option value="active">Active</option><option value="inactive">Inactive</option><option value="terminated">Terminated</option></select></label><div><button type="button" onClick={() => setEditing(false)}>Cancel</button> <button className="hrms-primary" type="submit">Save</button></div></form></div>}</section>;
}
