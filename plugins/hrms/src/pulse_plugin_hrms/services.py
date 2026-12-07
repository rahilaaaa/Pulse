from django.core.exceptions import ValidationError
from datetime import date, datetime, timedelta
import calendar
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.memberships.models import CompanyMembership
from apps.authorization.access import get_company_permissions

from .models import (
    AttendanceCorrection, AttendanceRecord, CompanyHoliday, Department,
    Designation, Employee, LeaveBalance, LeavePolicy, LeaveRequest,
    LeaveRequestHistory, LeaveType,
)


def authorized_employees(*, company, membership, permissions, attendance=False, include_self=True):
    """Existing permission-based scope: company managers, otherwise self/reports.

    Leave settings/decision permissions never widen the employee set.
    """
    qs = Employee.objects.filter(company=company)
    if membership.company_id != company.pk or membership.status != CompanyMembership.Status.ACTIVE:
        return qs.none()
    broad_permission = "hrms.attendance.manage" if attendance else "hrms.employee.manage"
    if broad_permission in permissions:
        return qs
    manager = Employee.objects.filter(company=company, membership=membership).values("pk")
    scope = Q(reporting_manager_id__in=manager)
    if include_self:
        scope |= Q(membership=membership)
    return qs.filter(scope)


def actor_employee_scope(*, company, actor, permission):
    """Enforce mutation permission and scope even for direct service callers."""
    membership = CompanyMembership.objects.filter(company=company, user=actor, status=CompanyMembership.Status.ACTIVE).first()
    permissions = get_company_permissions(user=actor, company=company)
    if membership is None or permission not in permissions or company.status != "active":
        return Employee.objects.none()
    return authorized_employees(company=company, membership=membership, permissions=permissions)


def dashboard_leave_balances(*, company, employee, today):
    """Project current balances without creating policies or balance rows."""
    policy = LeavePolicy.objects.filter(company=company).first() or LeavePolicy(company=company)
    # Clamp Feb 29 to Feb 28 in non-leap years, including legacy policies.
    start = date(today.year, policy.leave_year_start_month, min(policy.leave_year_start_day, calendar.monthrange(today.year, policy.leave_year_start_month)[1]))
    year = today.year if today >= start else today.year - 1
    existing = {b.leave_type_id: b for b in LeaveBalance.objects.filter(company=company, employee=employee, leave_year=year)}
    start = date(year, policy.leave_year_start_month, min(policy.leave_year_start_day, calendar.monthrange(year, policy.leave_year_start_month)[1]))
    end = date(year + 1, policy.leave_year_start_month, min(policy.leave_year_start_day, calendar.monthrange(year + 1, policy.leave_year_start_month)[1]))
    totals = {(r["leave_type_id"], r["status"]): r["days"] for r in LeaveRequest.objects.filter(company=company, employee=employee, start_date__gte=start, start_date__lt=end).values("leave_type_id", "status").annotate(days=Sum("duration"))}
    result = []
    for kind in LeaveType.objects.filter(company=company, is_active=True):
        balance = existing.get(kind.pk)
        allocated = balance.allocated_days if balance else kind.annual_allocation
        approved = totals.get((kind.pk, LeaveRequest.Status.APPROVED), Decimal("0"))
        pending = totals.get((kind.pk, LeaveRequest.Status.PENDING), Decimal("0"))
        result.append({"id": balance.pk if balance else None, "leave_type": kind.pk, "leave_type_name": kind.name, "leave_year": year, "allocated_days": str(allocated), "used_days": str(approved), "pending_days": str(pending), "available_days": str(allocated - approved - pending)})
    return result


def company_timezone(company):
    try:
        return ZoneInfo(company.timezone)
    except (ZoneInfoNotFoundError, AttributeError) as exc:
        raise ValidationError({"company": "The company timezone is invalid."}) from exc


def attendance_date_for(company, timestamp):
    return timezone.localtime(timestamp, company_timezone(company)).date()


def _same_company(obj, company, label):
    if obj is not None and obj.company_id != company.id:
        raise ValidationError({label: f"{label.title()} belongs to another company."})


def validate_employee_relationships(*, company, membership=None, department=None,
                                    designation=None, reporting_manager=None,
                                    employee=None):
    _same_company(department, company, "department")
    _same_company(designation, company, "designation")
    _same_company(reporting_manager, company, "reporting manager")
    if reporting_manager is not None and employee is not None and reporting_manager.pk == employee.pk:
        raise ValidationError({"reporting_manager": "An employee cannot manage themselves."})
    if membership is not None:
        if membership.company_id != company.id:
            raise ValidationError({"membership": "Membership belongs to another company."})
        if membership.status != CompanyMembership.Status.ACTIVE:
            raise ValidationError({"membership": "Membership must be active."})
        linked = Employee.objects.filter(company=company, membership=membership)
        if employee is not None:
            linked = linked.exclude(pk=employee.pk)
        if linked.exists():
            raise ValidationError({"membership": "This membership is already linked to an employee."})


@transaction.atomic
def create_employee(*, company, validated_data):
    membership = validated_data.get("membership")
    department = validated_data.get("department")
    designation = validated_data.get("designation")
    manager = validated_data.get("reporting_manager")
    validate_employee_relationships(
        company=company, membership=membership, department=department,
        designation=designation, reporting_manager=manager,
    )
    if membership is not None:
        validated_data["first_name"] = membership.user.first_name
        validated_data["last_name"] = membership.user.last_name
    return Employee.objects.create(company=company, **validated_data)


@transaction.atomic
def update_employee(*, employee, validated_data):
    membership = validated_data.get("membership", employee.membership)
    validate_employee_relationships(
        company=employee.company, membership=membership,
        department=validated_data.get("department", employee.department),
        designation=validated_data.get("designation", employee.designation),
        reporting_manager=validated_data.get("reporting_manager", employee.reporting_manager),
        employee=employee,
    )
    if membership is not None:
        validated_data["first_name"] = membership.user.first_name
        validated_data["last_name"] = membership.user.last_name
    for key, value in validated_data.items():
        setattr(employee, key, value)
    employee.save()
    return employee


@transaction.atomic
def link_employee_membership(*, employee, membership):
    validate_employee_relationships(company=employee.company, membership=membership, employee=employee)
    employee.membership = membership
    employee.first_name = membership.user.first_name
    employee.last_name = membership.user.last_name
    employee.save(update_fields=["membership", "first_name", "last_name", "updated_at"])
    return employee


def _active_employee_for_membership(*, company, membership):
    try:
        return Employee.objects.select_for_update().get(
            company=company,
            membership=membership,
            employment_status=Employee.EmploymentStatus.ACTIVE,
        )
    except Employee.DoesNotExist as exc:
        raise ValidationError({"employee": "No active HRMS employee record is linked to this membership."}) from exc


@transaction.atomic
def check_in_employee(*, company, membership):
    employee = _active_employee_for_membership(company=company, membership=membership)
    open_record = AttendanceRecord.objects.select_for_update().filter(
        company=company, employee=employee, check_out_at__isnull=True,
    ).first()
    if open_record is not None:
        raise ValidationError({"attendance": "The employee is already checked in."})
    now = timezone.now()
    try:
        return AttendanceRecord.objects.create(
            company=company,
            employee=employee,
            check_in_at=now,
            attendance_date=attendance_date_for(company, now),
            status=AttendanceRecord.Status.INCOMPLETE,
        )
    except IntegrityError as exc:
        raise ValidationError({"attendance": "The employee is already checked in."}) from exc


@transaction.atomic
def check_out_employee(*, company, membership):
    employee = _active_employee_for_membership(company=company, membership=membership)
    record = AttendanceRecord.objects.select_for_update().filter(
        company=company, employee=employee, check_out_at__isnull=True,
    ).first()
    if record is None:
        raise ValidationError({"attendance": "There is no open attendance session."})
    now = timezone.now()
    if now <= record.check_in_at:
        raise ValidationError({"attendance": "Check-out must be later than check-in."})
    record.check_out_at = now
    record.status = AttendanceRecord.Status.PRESENT
    record.save(update_fields=["check_out_at", "status", "updated_at"])
    return record


@transaction.atomic
def correct_attendance(*, record, actor, check_in_at, check_out_at, reason):
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "A correction reason is required."})
    if check_out_at is not None and check_out_at <= check_in_at:
        raise ValidationError({"check_out_at": "Check-out must be later than check-in."})
    previous = {
        "check_in_at": record.check_in_at,
        "check_out_at": record.check_out_at,
    }
    correction = AttendanceCorrection.objects.create(
        company=record.company,
        attendance=record,
        actor=actor,
        previous_check_in_at=record.check_in_at,
        previous_check_out_at=record.check_out_at,
        new_check_in_at=check_in_at,
        new_check_out_at=check_out_at,
        reason=reason,
    )
    record.check_in_at = check_in_at
    record.check_out_at = check_out_at
    record.attendance_date = attendance_date_for(record.company, check_in_at)
    record.status = (
        AttendanceRecord.Status.PRESENT
        if check_out_at is not None
        else AttendanceRecord.Status.INCOMPLETE
    )
    record.save(update_fields=["check_in_at", "check_out_at", "attendance_date", "status", "updated_at"])
    return record, correction


def get_leave_policy(company):
    policy, _created = LeavePolicy.objects.get_or_create(company=company)
    return policy


def leave_year_for(*, company, target_date):
    policy = get_leave_policy(company)
    start = date(target_date.year, policy.leave_year_start_month, policy.leave_year_start_day)
    return target_date.year if target_date >= start else target_date.year - 1


def calculate_leave_duration(*, company, start_date, end_date, is_half_day=False, half_day_period=""):
    if end_date < start_date:
        raise ValidationError({"end_date": "End date must not be earlier than start date."})
    policy = get_leave_policy(company)
    if is_half_day:
        if not policy.allow_half_day:
            raise ValidationError({"is_half_day": "Half-day leave is disabled by company policy."})
        if start_date != end_date:
            raise ValidationError({"is_half_day": "Half-day leave must cover one date."})
        if half_day_period not in {LeaveRequest.HalfDayPeriod.MORNING, LeaveRequest.HalfDayPeriod.AFTERNOON}:
            raise ValidationError({"half_day_period": "Select morning or afternoon."})
    holidays = set()
    if policy.exclude_holidays:
        holidays = set(CompanyHoliday.objects.filter(company=company, date__range=(start_date, end_date)).values_list("date", flat=True))
    total = Decimal("0")
    current = start_date
    while current <= end_date:
        excluded_weekend = policy.exclude_weekends and current.weekday() >= 5
        excluded_holiday = current in holidays
        if not excluded_weekend and not excluded_holiday:
            total += Decimal("0.5") if is_half_day else Decimal("1")
        current += timedelta(days=1)
    if total <= 0:
        raise ValidationError({"duration": "The selected dates contain no working leave days."})
    return total


def _balance_allowed(*, policy, leave_type):
    return policy.allow_negative_balance or leave_type.allow_negative_balance


@transaction.atomic
def sync_leave_balance(*, company, employee, leave_type, leave_year):
    balance, _created = LeaveBalance.objects.select_for_update().get_or_create(
        company=company,
        employee=employee,
        leave_type=leave_type,
        leave_year=leave_year,
        defaults={"allocated_days": leave_type.annual_allocation},
    )
    # A balance is created when the employee first opens the leave page. Keep
    # untouched balances aligned with the allocation configured by HR. Once
    # leave has activity, retain the historical allocation for that year.
    if (
        balance.used_days == Decimal("0")
        and balance.pending_days == Decimal("0")
        and balance.allocated_days != leave_type.annual_allocation
    ):
        balance.allocated_days = leave_type.annual_allocation
        balance.save(update_fields=["allocated_days", "updated_at"])
    requests = LeaveRequest.objects.filter(
        company=company, employee=employee, leave_type=leave_type,
        start_date__year__gte=leave_year - 1,
    )
    approved = Decimal("0")
    pending = Decimal("0")
    for request in requests:
        if leave_year_for(company=company, target_date=request.start_date) != leave_year:
            continue
        if request.status == LeaveRequest.Status.APPROVED:
            approved += request.duration
        elif request.status == LeaveRequest.Status.PENDING:
            pending += request.duration
    balance.used_days = approved
    balance.pending_days = pending
    balance.save(update_fields=["used_days", "pending_days", "updated_at"])
    return balance


def _record_leave_history(*, request, actor, new_status, comment="", previous_status=None):
    return LeaveRequestHistory.objects.create(
        company=request.company,
        leave_request=request,
        previous_status=request.status if previous_status is None else previous_status,
        new_status=new_status,
        actor=actor,
        comment=comment,
    )


@transaction.atomic
def submit_leave_request(*, company, employee, leave_type, start_date, end_date,
                         is_half_day, half_day_period, reason):
    employee = Employee.objects.select_for_update().get(pk=employee.pk, company=company)
    leave_type = LeaveType.objects.select_for_update().get(pk=leave_type.pk, company=company)
    if employee.employment_status != Employee.EmploymentStatus.ACTIVE:
        raise ValidationError({"employee": "Only active employees can request leave."})
    if not leave_type.is_active:
        raise ValidationError({"leave_type": "This leave type is inactive."})
    policy = get_leave_policy(company)
    today = attendance_date_for(company, timezone.now())
    if not policy.allow_past_requests and start_date < today:
        raise ValidationError({"start_date": "Past leave dates are not allowed."})
    leave_year = leave_year_for(company=company, target_date=start_date)
    if leave_year_for(company=company, target_date=end_date) != leave_year:
        raise ValidationError({"end_date": "A request cannot cross leave years."})
    duration = calculate_leave_duration(
        company=company, start_date=start_date, end_date=end_date,
        is_half_day=is_half_day, half_day_period=half_day_period,
    )
    overlap = LeaveRequest.objects.filter(
        company=company, employee=employee,
        status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
        start_date__lte=end_date, end_date__gte=start_date,
    ).exists()
    if overlap:
        raise ValidationError({"dates": "The selected dates overlap an existing leave request."})
    balance = sync_leave_balance(company=company, employee=employee, leave_type=leave_type, leave_year=leave_year)
    if not _balance_allowed(policy=policy, leave_type=leave_type) and balance.available_days < duration:
        raise ValidationError({"balance": "There is not enough available leave balance."})
    auto_approved = not (policy.approval_required and leave_type.requires_approval)
    status = LeaveRequest.Status.APPROVED if auto_approved else LeaveRequest.Status.PENDING
    request = LeaveRequest.objects.create(
        company=company, employee=employee, leave_type=leave_type,
        start_date=start_date, end_date=end_date, duration=duration,
        is_half_day=is_half_day, half_day_period=half_day_period or "",
        reason=reason, status=status,
        decided_at=timezone.now() if auto_approved else None,
    )
    _record_leave_history(request=request, actor=None, new_status=status)
    sync_leave_balance(company=company, employee=employee, leave_type=leave_type, leave_year=leave_year)
    return request


@transaction.atomic
def decide_leave_request(*, request_id, company, actor, approve, comment=""):
    employees = actor_employee_scope(company=company, actor=actor, permission="hrms.leave.decide")
    request = LeaveRequest.objects.select_for_update().select_related("employee", "leave_type").get(pk=request_id, company=company, employee__in=employees)
    if request.status != LeaveRequest.Status.PENDING:
        raise ValidationError({"status": "Only pending leave requests can be decided."})
    actor_membership_id = CompanyMembership.objects.filter(company=company, user=actor).values_list("id", flat=True).first()
    if request.employee.membership_id == actor_membership_id:
        raise ValidationError({"request": "An employee cannot approve their own leave request."})
    if not approve and not (comment or "").strip():
        raise ValidationError({"comment": "A rejection comment is required."})
    leave_year = leave_year_for(company=company, target_date=request.start_date)
    balance = sync_leave_balance(company=company, employee=request.employee, leave_type=request.leave_type, leave_year=leave_year)
    policy = get_leave_policy(company)
    if approve and not _balance_allowed(policy=policy, leave_type=request.leave_type) and balance.available_days + request.duration < request.duration:
        raise ValidationError({"balance": "There is no longer enough available leave balance."})
    previous_status = request.status
    new_status = LeaveRequest.Status.APPROVED if approve else LeaveRequest.Status.REJECTED
    request.status = new_status
    request.decided_at = timezone.now()
    request.decided_by = actor
    request.decision_comment = (comment or "").strip()
    request.save(update_fields=["status", "decided_at", "decided_by", "decision_comment", "updated_at"])
    _record_leave_history(request=request, actor=actor, new_status=new_status, comment=request.decision_comment, previous_status=previous_status)
    sync_leave_balance(company=company, employee=request.employee, leave_type=request.leave_type, leave_year=leave_year)
    return request


@transaction.atomic
def cancel_leave_request(*, request_id, company, actor, can_cancel_approved=False):
    request = LeaveRequest.objects.select_for_update().select_related("employee", "leave_type").get(pk=request_id, company=company)
    is_owner = request.employee.membership_id and request.employee.membership.user_id == actor.id
    if request.status == LeaveRequest.Status.PENDING and not is_owner:
        raise ValidationError({"request": "Only the employee can cancel this request."})
    if request.status == LeaveRequest.Status.APPROVED and not (can_cancel_approved and actor_employee_scope(company=company, actor=actor, permission="hrms.leave.manage").filter(pk=request.employee_id).exists()):
        raise ValidationError({"request": "Approved leave requires authorized cancellation."})
    if request.status not in {LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED}:
        raise ValidationError({"status": "This leave request is already decided or cancelled."})
    previous_status = request.status
    request.status = LeaveRequest.Status.CANCELLED
    request.decided_at = timezone.now()
    request.decided_by = actor
    request.save(update_fields=["status", "decided_at", "decided_by", "updated_at"])
    _record_leave_history(request=request, actor=actor, new_status=LeaveRequest.Status.CANCELLED, previous_status=previous_status)
    sync_leave_balance(company=company, employee=request.employee, leave_type=request.leave_type, leave_year=leave_year_for(company=company, target_date=request.start_date))
    return request
