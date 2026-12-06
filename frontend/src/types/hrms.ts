export interface HrmsEmployee {
  id: number;
  employee_number: string;
  first_name: string;
  last_name: string;
  email: string | null;
  membership_id: number | null;
  department: number | null;
  department_name: string | null;
  designation: number | null;
  designation_name: string | null;
  reporting_manager: number | null;
  reporting_manager_name: string | null;
  joining_date: string;
  employment_status: "active" | "inactive" | "terminated";
}

export interface HrmsLookup { id: number; name: string; is_active: boolean; }
export interface EligibleMembership { id: number; user_id: number; email: string; first_name: string; last_name: string; }
export interface AttendanceRecord { id: number; employee: number; employee_name: string; attendance_date: string; check_in_at: string; check_out_at: string | null; worked_duration_seconds: number | null; status: "present" | "incomplete"; }
export interface AttendancePage { count: number; next: string | null; previous: string | null; results: AttendanceRecord[]; }
export interface AttendanceSummary { date: string; present: number; incomplete: number; absent: number | null; absent_available: boolean; total_active_employees: number; }
export interface LeaveType { id: number; name: string; description: string; is_paid: boolean; annual_allocation: string; requires_approval: boolean; allow_negative_balance: boolean; is_active: boolean; }
export interface CompanyHoliday { id: number; date: string; name: string; is_active?: boolean; }
export interface LeaveBalance { id: number; leave_type: number; leave_type_name: string; leave_year: number; allocated_days: string; used_days: string; pending_days: string; available_days: string; }
export interface LeaveRequest { id: number; employee: number; employee_name: string; leave_type: number; leave_type_name: string; start_date: string; end_date: string; duration: string; is_half_day: boolean; half_day_period: string; reason: string; status: "pending" | "approved" | "rejected" | "cancelled"; decision_comment: string; }
export interface HrmsSummary { total_active_employees?: number; present_employees?: number; incomplete_attendance?: number; pending_leave_requests?: number; pending_leave_approvals?: number; }
export interface HrmsDashboard {
  company_id: number;
  date: string;
  timezone: string;
  widgets: {
    profile?: {
      id: number;
      employee_number: string;
      name: string;
      department: string | null;
      designation: string | null;
      joining_date: string;
      employment_status: string;
    };
    attendance?: {
      date: string;
      record: AttendanceRecord | null;
      worked_duration_seconds: number;
      can_check_in: boolean;
      can_check_out: boolean;
    };
    leave?: { balances: Array<Omit<LeaveBalance, "id"> & { id: number | null }>; recent_requests: LeaveRequest[]; can_request: boolean };
    holidays?: Array<{ id: number; date: string; name: string }>;
    hr?: HrmsSummary;
    team?: HrmsSummary;
  };
}
