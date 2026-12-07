import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { createDepartment, createDesignation, createEmployee, getDepartments, getDesignations, getEligibleMemberships, getEmployees } from "../../api/hrms";
import type { EligibleMembership, HrmsEmployee, HrmsLookup } from "../../types/hrms";
import "./EmployeesPage.css";

export default function EmployeesPage() {
  const [employees, setEmployees] = useState<HrmsEmployee[]>([]);
  const [departments, setDepartments] = useState<HrmsLookup[]>([]);
  const [designations, setDesignations] = useState<HrmsLookup[]>([]);
  const [memberships, setMemberships] = useState<EligibleMembership[]>([]);
  const [open, setOpen] = useState(false);
  const [membershipId, setMembershipId] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [departmentName, setDepartmentName] = useState("");
  const [designationName, setDesignationName] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    const [people, deps, roles, eligible] = await Promise.all([getEmployees(), getDepartments(), getDesignations(), getEligibleMemberships()]);
    setEmployees(people); setDepartments(deps); setDesignations(roles); setMemberships(eligible);
  };
  useEffect(() => { void load().catch(() => setError("Unable to load employees.")); }, []);
  const addDepartment = async () => { if (!departmentName.trim()) return; try { await createDepartment(departmentName.trim()); setDepartmentName(""); await load(); } catch { setError("Unable to save department."); } };
  const addDesignation = async () => { if (!designationName.trim()) return; try { await createDesignation(designationName.trim()); setDesignationName(""); await load(); } catch { setError("Unable to save designation."); } };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setError("");
    const data = new FormData(event.currentTarget);
    const membership = String(data.get("membership_id") || "");
    const employeeNumber = String(data.get("employee_number") || "").trim();
    if (membership && employees.some((employee) => String(employee.membership_id) === membership)) {
      setError("This company user is already linked to an employee.");
      return;
    }
    if (employees.some((employee) => employee.employee_number === employeeNumber)) {
      setError("An employee with this number already exists.");
      return;
    }
    try {
      await createEmployee({ employee_number: employeeNumber, first_name: firstName, last_name: lastName, joining_date: data.get("joining_date"), department_id: Number(data.get("department_id")) || null, designation_id: Number(data.get("designation_id")) || null, reporting_manager_id: Number(data.get("reporting_manager_id")) || null, membership_id: membership ? Number(membership) : null });
      setOpen(false); event.currentTarget.reset(); setMembershipId(""); setFirstName(""); setLastName("");
      try { await load(); } catch { setError("Employee was saved, but the employee list could not be refreshed."); }
    } catch (caught) {
      const responseData = (caught as { response?: { data?: unknown } }).response?.data;
      if (responseData && typeof responseData === "object") {
        const detail = Object.entries(responseData as Record<string, unknown>).map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ");
        setError(detail || "Unable to save employee. Check the entered details.");
      } else setError("Unable to save employee. Check the entered details.");
    }
  };

  return <section className="hrms-page">
    <div className="hrms-heading"><div><span className="hrms-eyebrow">HRMS</span><h1>Employees</h1></div><button className="hrms-primary" onClick={() => setOpen(true)}>Add employee</button></div>
    {error && <p className="hrms-error">{error}</p>}
    <div className="hrms-card"><table><thead><tr><th>Employee ID</th><th>Name</th><th>Department</th><th>Designation</th><th>Joining date</th><th>Status</th><th /></tr></thead><tbody>{employees.map((employee) => <tr key={employee.id}><td>{employee.employee_number}</td><td>{employee.first_name} {employee.last_name}</td><td>{employee.department_name || "—"}</td><td>{employee.designation_name || "—"}</td><td>{employee.joining_date}</td><td>{employee.employment_status}</td><td><Link to={`/hrms/employees/${employee.id}`}>View</Link></td></tr>)}</tbody></table>{!employees.length && <p className="hrms-empty">No employees yet.</p>}</div>
    <div className="hrms-card hrms-two hrms-lookups"><div><h3>Departments</h3><ul className="hrms-lookup-list">{departments.filter((item) => item.is_active).map((item) => <li key={item.id}>{item.name}</li>)}</ul>{!departments.some((item) => item.is_active) && <p>None</p>}<input value={departmentName} onChange={(event) => setDepartmentName(event.target.value)} placeholder="New department" /><button className="hrms-primary" onClick={() => void addDepartment()}>Add</button></div><div><h3>Designations</h3><ul className="hrms-lookup-list">{designations.filter((item) => item.is_active).map((item) => <li key={item.id}>{item.name}</li>)}</ul>{!designations.some((item) => item.is_active) && <p>None</p>}<input value={designationName} onChange={(event) => setDesignationName(event.target.value)} placeholder="New designation" /><button className="hrms-primary" onClick={() => void addDesignation()}>Add</button></div></div>
    {open && <div className="hrms-modal"><form className="hrms-form" onSubmit={submit}><div className="hrms-heading"><h2>Add employee</h2><button type="button" onClick={() => setOpen(false)}>×</button></div><label>Existing company user<select name="membership_id" value={membershipId} onChange={(event) => { const value = event.target.value; const item = memberships.find((candidate) => String(candidate.id) === value); setMembershipId(value); setFirstName(item?.first_name || ""); setLastName(item?.last_name || ""); }}><option value="">No platform access</option>{memberships.map((item) => <option key={item.id} value={item.id}>{item.first_name} {item.last_name} — {item.email}</option>)}</select></label><label>Employee number<input name="employee_number" required /></label><div className="hrms-two"><label>First name<input name="first_name" value={firstName} onChange={(event) => setFirstName(event.target.value)} readOnly={Boolean(membershipId)} required /></label><label>Last name<input name="last_name" value={lastName} onChange={(event) => setLastName(event.target.value)} readOnly={Boolean(membershipId)} /></label></div><div className="hrms-two"><label>Joining date<input name="joining_date" type="date" required /></label><label>Department<select name="department_id"><option value="">None</option>{departments.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label></div><div className="hrms-two"><label>Designation<select name="designation_id"><option value="">None</option>{designations.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Reporting manager<select name="reporting_manager_id"><option value="">None</option>{employees.map((item) => <option key={item.id} value={item.id}>{item.first_name} {item.last_name}</option>)}</select></label></div><button className="hrms-primary" type="submit">Create employee</button></form></div>}
  </section>;
}
