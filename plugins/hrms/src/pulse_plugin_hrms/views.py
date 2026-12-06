from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.http import Http404
from django.db.models import Q
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateAPIView, ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone

from apps.authorization.access import has_company_permission, get_company_permissions
from apps.memberships.models import CompanyMembership
from apps.memberships.permissions.company_access import HasActiveCompany
from apps.company_modules.permissions import HasInstalledModule

from .models import (
    AttendanceRecord, CompanyHoliday, Department, Designation, Employee,
    LeaveBalance, LeavePolicy, LeaveRequest, LeaveType,
)
from .permissions import HasHRMSPermission
from .serializers import (
    AttendanceCorrectionSerializer, AttendanceSerializer, DepartmentSerializer,
    DesignationSerializer, EmployeeSerializer, EmployeeWriteSerializer,
    CompanyHolidaySerializer, LeaveBalanceSerializer, LeaveDecisionSerializer,
    LeavePolicySerializer, LeaveRequestCreateSerializer, LeaveRequestSerializer,
    LeaveTypeSerializer,
)
from .services import (
    attendance_date_for, check_in_employee, check_out_employee,
    correct_attendance, cancel_leave_request, decide_leave_request,
    get_leave_policy, link_employee_membership, submit_leave_request,
    sync_leave_balance, authorized_employees, dashboard_leave_balances,
)


class HRMSMethodMixin:
    module_key = "hrms"
    permission_classes = [IsAuthenticated, HasHRMSPermission]


class EmployeeCollectionView(HRMSMethodMixin, ListCreateAPIView):
    permission_map = {"GET": "hrms.employee.view", "POST": "hrms.employee.manage"}
    serializer_class = EmployeeSerializer

    def get_queryset(self):
        qs = Employee.objects.filter(company=self.request.company).select_related(
            "membership__user", "department", "designation", "reporting_manager"
        )
        return qs.filter(pk__in=_employee_scope(self.request))

    def get_serializer_class(self):
        return EmployeeWriteSerializer if self.request.method == "POST" else EmployeeSerializer

    def get_serializer_context(self):
        return {"company": self.request.company}

    def perform_create(self, serializer):
        serializer.save()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(
            EmployeeSerializer(serializer.instance, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED,
        )


class EmployeeDetailView(HRMSMethodMixin, RetrieveUpdateAPIView):
    permission_map = {"GET": "hrms.employee.view", "PATCH": "hrms.employee.manage"}
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        qs = Employee.objects.filter(company=self.request.company).select_related(
            "membership__user", "department", "designation", "reporting_manager"
        )
        return qs.filter(pk__in=_employee_scope(self.request))

    def get_serializer_class(self):
        return EmployeeWriteSerializer if self.request.method == "PATCH" else EmployeeSerializer

    def get_serializer_context(self):
        return {"company": self.request.company}

    def perform_update(self, serializer):
        serializer.save()


class MyEmployeeView(HRMSMethodMixin, RetrieveUpdateAPIView):
    permission_map = {"GET": "hrms.employee.view", "PATCH": "hrms.employee.manage"}
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return get_object_or_404(
            Employee.objects.select_related("membership__user", "department", "designation", "reporting_manager"),
            company=self.request.company,
            membership=self.request.company_membership,
        )

    def get_serializer_class(self):
        return EmployeeWriteSerializer if self.request.method == "PATCH" else EmployeeSerializer

    def get_serializer_context(self):
        return {"company": self.request.company}

    def perform_update(self, serializer):
        serializer.save()


class EligibleMembershipListView(HRMSMethodMixin, ListAPIView):
    permission_map = {"GET": "hrms.employee.manage"}

    def get_queryset(self):
        return CompanyMembership.objects.filter(
            company=self.request.company,
            status=CompanyMembership.Status.ACTIVE,
        ).exclude(employee_records__isnull=False).select_related("user").order_by("user__first_name", "user__last_name")

    def list(self, request, *args, **kwargs):
        return Response([
            {"id": item.id, "user_id": item.user_id, "email": item.user.email, "first_name": item.user.first_name, "last_name": item.user.last_name}
            for item in self.get_queryset()
        ])


class LinkEmployeeMembershipView(HRMSMethodMixin, APIView):
    permission_map = {"POST": "hrms.employee.manage"}

    def post(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk, company=request.company)
        membership_id = request.data.get("membership_id")
        membership = get_object_or_404(CompanyMembership.objects.select_related("user"), pk=membership_id, company=request.company)
        try:
            employee = link_employee_membership(employee=employee, membership=membership)
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(EmployeeSerializer(employee, context={"company": request.company}).data)


class CompanyScopedCrudMixin(HRMSMethodMixin):
    model = None
    serializer_class = None
    view_permission = None
    manage_permission = None

    def get_queryset(self):
        return self.model.objects.filter(company=self.request.company)

    def get_serializer_context(self):
        return {"company": self.request.company}

    def perform_create(self, serializer):
        serializer.save(company=self.request.company)


class DepartmentListView(CompanyScopedCrudMixin, ListCreateAPIView):
    model = Department
    serializer_class = DepartmentSerializer
    permission_map = {"GET": "hrms.department.view", "POST": "hrms.department.manage"}


class DepartmentDetailView(CompanyScopedCrudMixin, RetrieveUpdateAPIView):
    model = Department
    serializer_class = DepartmentSerializer
    permission_map = {"GET": "hrms.department.view", "PATCH": "hrms.department.manage"}


class DesignationListView(CompanyScopedCrudMixin, ListCreateAPIView):
    model = Designation
    serializer_class = DesignationSerializer
    permission_map = {"GET": "hrms.designation.view", "POST": "hrms.designation.manage"}


class DesignationDetailView(CompanyScopedCrudMixin, RetrieveUpdateAPIView):
    model = Designation
    serializer_class = DesignationSerializer
    permission_map = {"GET": "hrms.designation.view", "PATCH": "hrms.designation.manage"}


class AttendancePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class AttendanceSelfMixin(HRMSMethodMixin):
    def get_self_employee(self):
        return get_object_or_404(
            Employee.objects.filter(
                company=self.request.company,
                membership=self.request.company_membership,
                employment_status=Employee.EmploymentStatus.ACTIVE,
            ),
        )


class AttendanceCheckInView(AttendanceSelfMixin, APIView):
    permission_map = {"POST": "hrms.attendance.check_in"}

    def post(self, request):
        try:
            record = check_in_employee(company=request.company, membership=request.company_membership)
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AttendanceSerializer(record).data, status=status.HTTP_201_CREATED)


class AttendanceCheckOutView(AttendanceSelfMixin, APIView):
    permission_map = {"POST": "hrms.attendance.check_out"}

    def post(self, request):
        try:
            record = check_out_employee(company=request.company, membership=request.company_membership)
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AttendanceSerializer(record).data)


def _attendance_scope(request):
    qs = AttendanceRecord.objects.filter(company=request.company).select_related("employee", "employee__department")
    return qs.filter(employee__in=_employee_scope(request, attendance=True))


def _parse_date_filter(value, field_name):
    if not value:
        return None
    from rest_framework.fields import DateField
    try:
        return DateField().to_internal_value(value)
    except Exception as exc:
        raise DRFValidationError({field_name: "Use an ISO date (YYYY-MM-DD)."}) from exc


class AttendanceSelfView(AttendanceSelfMixin, ListAPIView):
    permission_map = {"GET": "hrms.attendance.view"}
    serializer_class = AttendanceSerializer
    pagination_class = AttendancePagination

    def get_queryset(self):
        employee = self.get_self_employee()
        qs = AttendanceRecord.objects.filter(company=self.request.company, employee=employee).select_related("employee")
        date_from = _parse_date_filter(self.request.query_params.get("date_from"), "date_from")
        date_to = _parse_date_filter(self.request.query_params.get("date_to"), "date_to")
        if date_from and date_to and date_from > date_to:
            raise DRFValidationError({"date_to": "date_to must not be earlier than date_from."})
        if date_from:
            qs = qs.filter(attendance_date__gte=date_from)
        if date_to:
            qs = qs.filter(attendance_date__lte=date_to)
        return qs


class AttendanceListView(HRMSMethodMixin, ListAPIView):
    permission_map = {"GET": "hrms.attendance.view"}
    serializer_class = AttendanceSerializer
    pagination_class = AttendancePagination

    def get_queryset(self):
        qs = _attendance_scope(self.request)
        date_from = _parse_date_filter(self.request.query_params.get("date_from"), "date_from")
        date_to = _parse_date_filter(self.request.query_params.get("date_to"), "date_to")
        if date_from and date_to and date_from > date_to:
            raise DRFValidationError({"date_to": "date_to must not be earlier than date_from."})
        if date_from:
            qs = qs.filter(attendance_date__gte=date_from)
        if date_to:
            qs = qs.filter(attendance_date__lte=date_to)
        employee_id = self.request.query_params.get("employee_id")
        department_id = self.request.query_params.get("department_id")
        if employee_id:
            qs = qs.filter(employee_id=employee_id)
        if department_id:
            qs = qs.filter(employee__department_id=department_id)
        if self.request.query_params.get("open") in {"1", "true", "yes"}:
            qs = qs.filter(check_out_at__isnull=True)
        return qs


class AttendanceDetailView(AttendanceListView):
    def get_queryset(self):
        return super().get_queryset().filter(pk=self.kwargs["pk"])

    def get(self, request, pk):
        return Response(AttendanceSerializer(get_object_or_404(self.get_queryset(), pk=pk)).data)


class AttendanceCorrectionView(HRMSMethodMixin, APIView):
    permission_map = {"PATCH": "hrms.attendance.manage"}

    def patch(self, request, pk):
        record = get_object_or_404(AttendanceRecord.objects.filter(company=request.company), pk=pk)
        serializer = AttendanceCorrectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            record, _correction = correct_attendance(
                record=record,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AttendanceSerializer(record).data)


class AttendanceSummaryView(HRMSMethodMixin, APIView):
    permission_map = {"GET": "hrms.attendance.view"}

    def get(self, request):
        requested = _parse_date_filter(request.query_params.get("date"), "date")
        selected_date = requested or attendance_date_for(request.company, timezone.now())
        qs = _attendance_scope(request).filter(attendance_date=selected_date)
        return Response({
            "date": selected_date,
            "present": qs.filter(status=AttendanceRecord.Status.PRESENT).values("employee_id").distinct().count(),
            "incomplete": qs.filter(status=AttendanceRecord.Status.INCOMPLETE).values("employee_id").distinct().count(),
            "absent": None,
            "absent_available": False,
            "total_active_employees": _employee_scope(request, attendance=True).filter(employment_status=Employee.EmploymentStatus.ACTIVE).count(),
        })


class LeaveTypeListView(CompanyScopedCrudMixin, ListCreateAPIView):
    model = LeaveType
    serializer_class = LeaveTypeSerializer
    permission_map = {"GET": "hrms.leave.view", "POST": "hrms.leave.manage"}

    def get_queryset(self):
        qs = super().get_queryset()
        if not has_company_permission(user=self.request.user, company=self.request.company, permission="hrms.leave.manage"):
            qs = qs.filter(is_active=True)
        return qs


class LeaveTypeDetailView(CompanyScopedCrudMixin, RetrieveUpdateAPIView):
    model = LeaveType
    serializer_class = LeaveTypeSerializer
    permission_map = {"GET": "hrms.leave.view", "PATCH": "hrms.leave.manage"}


class LeavePolicyView(HRMSMethodMixin, RetrieveUpdateAPIView):
    permission_map = {"GET": "hrms.leave.view", "PATCH": "hrms.leave.manage"}
    serializer_class = LeavePolicySerializer

    def get_object(self):
        policy, _created = LeavePolicy.objects.get_or_create(company=self.request.company)
        return policy

    def get_serializer_context(self):
        return {"company": self.request.company}


class HolidayListView(CompanyScopedCrudMixin, ListCreateAPIView):
    model = CompanyHoliday
    serializer_class = CompanyHolidaySerializer
    permission_map = {"GET": "hrms.holiday.view", "POST": "hrms.holiday.manage"}


class HolidayDetailView(CompanyScopedCrudMixin, RetrieveUpdateAPIView):
    model = CompanyHoliday
    serializer_class = CompanyHolidaySerializer
    permission_map = {"GET": "hrms.holiday.view", "PATCH": "hrms.holiday.manage"}


def _current_leave_year(company):
    from .services import leave_year_for
    return leave_year_for(company=company, target_date=attendance_date_for(company, timezone.now()))


def _employee_scope(request, *, attendance=False, include_self=True):
    return authorized_employees(company=request.company, membership=request.company_membership,
        permissions=get_company_permissions(user=request.user, company=request.company),
        attendance=attendance, include_self=include_self)


def _leave_balance_queryset(request):
    return LeaveBalance.objects.filter(company=request.company, employee__in=_employee_scope(request)).select_related("employee", "leave_type")


class LeaveBalanceListView(HRMSMethodMixin, ListAPIView):
    permission_map = {"GET": "hrms.leave.view"}
    serializer_class = LeaveBalanceSerializer

    def get_queryset(self):
        selected_year = int(self.request.query_params.get("leave_year", _current_leave_year(self.request.company)))
        qs = _leave_balance_queryset(self.request).filter(leave_year=selected_year)
        employee_id = self.request.query_params.get("employee_id")
        if employee_id:
            qs = qs.filter(employee_id=employee_id)
        # Ensure current balances exist without resetting historical allocations.
        active_types = LeaveType.objects.filter(company=self.request.company, is_active=True)
        employees = _employee_scope(self.request).filter(employment_status=Employee.EmploymentStatus.ACTIVE)
        if employee_id:
            employees = employees.filter(pk=employee_id)
        for employee in employees:
            for leave_type in active_types:
                sync_leave_balance(company=self.request.company, employee=employee, leave_type=leave_type, leave_year=selected_year)
        return qs


class LeaveBalanceMeView(LeaveBalanceListView):
    def get_queryset(self):
        employee = get_object_or_404(Employee, company=self.request.company, membership=self.request.company_membership)
        selected_year = int(self.request.query_params.get("leave_year", _current_leave_year(self.request.company)))
        for leave_type in LeaveType.objects.filter(company=self.request.company, is_active=True):
            sync_leave_balance(company=self.request.company, employee=employee, leave_type=leave_type, leave_year=selected_year)
        return LeaveBalance.objects.filter(company=self.request.company, employee=employee, leave_year=selected_year).select_related("employee", "leave_type")


def _leave_request_scope(request):
    qs = LeaveRequest.objects.filter(company=request.company).select_related("employee", "employee__department", "leave_type", "decided_by").prefetch_related("history")
    return qs.filter(employee__in=_employee_scope(request))


class LeaveRequestListView(HRMSMethodMixin, ListCreateAPIView):
    pagination_class = AttendancePagination
    permission_map = {"GET": "hrms.leave.view", "POST": "hrms.leave.request"}
    serializer_class = LeaveRequestSerializer

    def get_queryset(self):
        qs = _leave_request_scope(self.request)
        if self.request.query_params.get("self") == "true":
            qs = qs.filter(employee__membership=self.request.company_membership)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        employee_id = self.request.query_params.get("employee_id")
        leave_type_id = self.request.query_params.get("leave_type_id")
        department_id = self.request.query_params.get("department_id")
        if employee_id:
            qs = qs.filter(employee_id=employee_id)
        if leave_type_id:
            qs = qs.filter(leave_type_id=leave_type_id)
        if department_id:
            qs = qs.filter(employee__department_id=department_id)
        date_from = _parse_date_filter(self.request.query_params.get("date_from"), "date_from")
        date_to = _parse_date_filter(self.request.query_params.get("date_to"), "date_to")
        if date_from:
            qs = qs.filter(end_date__gte=date_from)
        if date_to:
            qs = qs.filter(start_date__lte=date_to)
        return qs

    def get_serializer_context(self):
        return {"company": self.request.company}

    def create(self, request, *args, **kwargs):
        serializer = LeaveRequestCreateSerializer(data=request.data, context={"company": request.company})
        serializer.is_valid(raise_exception=True)
        employee = get_object_or_404(Employee, company=request.company, membership=request.company_membership)
        try:
            leave_request = submit_leave_request(employee=employee, company=request.company, **serializer.validated_data)
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(LeaveRequestSerializer(leave_request, context={"company": request.company}).data, status=status.HTTP_201_CREATED)


class LeaveRequestDetailView(HRMSMethodMixin, APIView):
    permission_map = {"GET": "hrms.leave.view"}

    def get(self, request, pk):
        return Response(LeaveRequestSerializer(get_object_or_404(_leave_request_scope(request), pk=pk), context={"company": request.company}).data)


class LeaveDecisionView(HRMSMethodMixin, APIView):
    permission_map = {"POST": "hrms.leave.decide"}

    def post(self, request, pk, action):
        if action not in {"approve", "reject"}:
            raise Http404("Unknown leave action.")
        serializer = LeaveDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            leave_request = decide_leave_request(
                request_id=pk, company=request.company, actor=request.user,
                approve=action == "approve", **serializer.validated_data,
            )
        except LeaveRequest.DoesNotExist:
            raise Http404("Leave request not found.")
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(LeaveRequestSerializer(leave_request).data)


class LeaveCancelView(HRMSMethodMixin, APIView):
    permission_any_map = {"POST": ["hrms.leave.request", "hrms.leave.manage"]}

    def post(self, request, pk):
        can_cancel_approved = has_company_permission(user=request.user, company=request.company, permission="hrms.leave.manage")
        try:
            leave_request = cancel_leave_request(request_id=pk, company=request.company, actor=request.user, can_cancel_approved=can_cancel_approved)
        except LeaveRequest.DoesNotExist:
            raise Http404("Leave request not found.")
        except DjangoValidationError as exc:
            return Response(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(LeaveRequestSerializer(leave_request).data)


class HRMSDashboardView(APIView):
    """Return only dashboard sections authorized for the active company."""

    permission_classes = [IsAuthenticated, HasActiveCompany, HasInstalledModule]
    module_key = "hrms"

    def get(self, request):
        company = request.company
        membership = request.company_membership
        now = timezone.now()
        today = attendance_date_for(company, now)
        permissions = get_company_permissions(user=request.user, company=company)
        employee = Employee.objects.filter(company=company, membership=membership,
            employment_status=Employee.EmploymentStatus.ACTIVE).select_related("department", "designation").first()
        widgets = {}
        if employee is not None and "hrms.employee.view" in permissions:
            widgets["profile"] = {
                "id": employee.id, "employee_number": employee.employee_number,
                "name": f"{employee.first_name} {employee.last_name}".strip(),
                "department": employee.department.name if employee.department else None,
                "designation": employee.designation.name if employee.designation else None,
                "joining_date": employee.joining_date, "employment_status": employee.employment_status,
            }
        if employee is not None and "hrms.attendance.view" in permissions:
            records = AttendanceRecord.objects.filter(company=company, employee=employee).select_related("employee")
            current = records.filter(check_out_at__isnull=True).first()
            today_records = list(records.filter(attendance_date=today))
            latest = today_records[0] if today_records else None
            widgets["attendance"] = {
                "date": today, "record": AttendanceSerializer(current or latest).data if current or latest else None,
                "worked_duration_seconds": sum(r.worked_duration_seconds or 0 for r in today_records),
                "can_check_in": current is None and "hrms.attendance.check_in" in permissions,
                "can_check_out": current is not None and "hrms.attendance.check_out" in permissions,
            }
        if employee is not None and "hrms.leave.view" in permissions:
            requests = LeaveRequest.objects.filter(company=company, employee=employee).select_related("employee", "leave_type").prefetch_related("history")[:5]
            widgets["leave"] = {"balances": dashboard_leave_balances(company=company, employee=employee, today=today),
                "recent_requests": LeaveRequestSerializer(requests, many=True).data,
                "can_request": "hrms.leave.request" in permissions}
        if "hrms.holiday.view" in permissions:
            widgets["holidays"] = list(CompanyHoliday.objects.filter(company=company, date__gte=today).order_by("date", "name").values("id", "date", "name")[:5])

        # Company scope is selected per capability; a user may receive both sections.
        direct_reports = Employee.objects.filter(company=company, reporting_manager__company=company,
            reporting_manager__membership=membership)
        has_reports = direct_reports.exists()
        active = Employee.objects.filter(company=company, employment_status=Employee.EmploymentStatus.ACTIVE, joining_date__lte=today)
        def section(broad):
            return widgets.setdefault("hr" if broad else "team", {})
        if "hrms.employee.view" in permissions:
            broad = "hrms.employee.manage" in permissions
            if broad or has_reports:
                section(broad)["total_active_employees"] = (active if broad else active.filter(pk__in=direct_reports)).count()
        if "hrms.attendance.view" in permissions:
            broad = "hrms.attendance.manage" in permissions
            if broad or has_reports:
                employees = active if broad else active.filter(pk__in=direct_reports)
                records = AttendanceRecord.objects.filter(company=company, employee__in=employees, attendance_date=today)
                section(broad).update({
                    "present_employees": records.values("employee_id").distinct().count(),
                    "incomplete_attendance": records.filter(check_out_at__isnull=True).values("employee_id").distinct().count(),
                })
        if "hrms.leave.view" in permissions:
            broad = "hrms.employee.manage" in permissions
            if broad or has_reports:
                employees = Employee.objects.filter(company=company) if broad else direct_reports
                requests = LeaveRequest.objects.filter(company=company, employee__in=employees)
                section(broad)["pending_leave_requests"] = requests.filter(status=LeaveRequest.Status.PENDING).count()
                if "hrms.leave.decide" in permissions:
                    section(broad)["pending_leave_approvals"] = requests.filter(status=LeaveRequest.Status.PENDING).exclude(employee__membership=membership).count()
        return Response({"company_id": company.pk, "date": today, "timezone": company.timezone, "widgets": widgets})
