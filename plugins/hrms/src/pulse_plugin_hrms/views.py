from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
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

from apps.authorization.access import has_company_permission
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
    sync_leave_balance,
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
        if has_company_permission(user=self.request.user, company=self.request.company, permission="hrms.employee.manage"):
            return qs
        membership = self.request.company_membership
        return qs.filter(
            membership=membership
        ) | qs.filter(reporting_manager__membership=membership)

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
        if has_company_permission(user=self.request.user, company=self.request.company, permission="hrms.employee.manage"):
            return qs
        membership = self.request.company_membership
        return qs.filter(membership=membership) | qs.filter(reporting_manager__membership=membership)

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
    if has_company_permission(user=request.user, company=request.company, permission="hrms.attendance.manage"):
        return qs
    membership = request.company_membership
    return qs.filter(employee__membership=membership) | qs.filter(employee__reporting_manager__membership=membership)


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
            "total_active_employees": Employee.objects.filter(company=request.company, employment_status=Employee.EmploymentStatus.ACTIVE).count(),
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


def _leave_balance_queryset(request):
    qs = LeaveBalance.objects.filter(company=request.company).select_related("employee", "leave_type")
    if has_company_permission(user=request.user, company=request.company, permission="hrms.leave.manage") or has_company_permission(user=request.user, company=request.company, permission="hrms.leave.decide"):
        return qs
    membership = request.company_membership
    return qs.filter(employee__membership=membership) | qs.filter(employee__reporting_manager__membership=membership)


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
        employees = Employee.objects.filter(company=self.request.company, employment_status=Employee.EmploymentStatus.ACTIVE)
        if not (has_company_permission(user=self.request.user, company=self.request.company, permission="hrms.leave.manage") or has_company_permission(user=self.request.user, company=self.request.company, permission="hrms.leave.decide")):
            membership = self.request.company_membership
            employees = employees.filter(Q(membership=membership) | Q(reporting_manager__membership=membership))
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
    broad = has_company_permission(user=request.user, company=request.company, permission="hrms.leave.manage") or has_company_permission(user=request.user, company=request.company, permission="hrms.leave.decide")
    if broad:
        return qs
    membership = request.company_membership
    return qs.filter(employee__membership=membership) | qs.filter(employee__reporting_manager__membership=membership)


class LeaveRequestListView(HRMSMethodMixin, ListCreateAPIView):
    permission_map = {"GET": "hrms.leave.view", "POST": "hrms.leave.request"}
    serializer_class = LeaveRequestSerializer

    def get_queryset(self):
        qs = _leave_request_scope(self.request)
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
        serializer = LeaveDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            leave_request = decide_leave_request(
                request_id=pk, company=request.company, actor=request.user,
                approve=action == "approve", **serializer.validated_data,
            )
        except LeaveRequest.DoesNotExist:
            raise get_object_or_404(LeaveRequest, pk=pk, company=request.company)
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
            raise get_object_or_404(LeaveRequest, pk=pk, company=request.company)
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
        today = attendance_date_for(company, timezone.now())
        permissions = {
            name: has_company_permission(user=request.user, company=company, permission=name)
            for name in (
                "hrms.employee.view", "hrms.employee.manage",
                "hrms.attendance.view", "hrms.attendance.manage",
                "hrms.leave.view", "hrms.leave.decide", "hrms.leave.manage",
                "hrms.holiday.view",
            )
        }
        employee = None
        if permissions["hrms.employee.view"]:
            employee = Employee.objects.filter(
                company=company, membership=membership,
                employment_status=Employee.EmploymentStatus.ACTIVE,
            ).select_related("department", "designation").first()

        widgets = {}
        if employee is not None:
            widgets["profile"] = {
                "id": employee.id,
                "employee_number": employee.employee_number,
                "name": f"{employee.first_name} {employee.last_name}".strip(),
                "department": employee.department.name if employee.department else None,
                "designation": employee.designation.name if employee.designation else None,
                "joining_date": employee.joining_date,
                "employment_status": employee.employment_status,
            }

        if permissions["hrms.attendance.view"] and employee is not None:
            today_record = AttendanceRecord.objects.filter(
                company=company, employee=employee, attendance_date=today,
            ).order_by("-check_in_at").first()
            attendance_widget = {
                "date": today,
                "record": AttendanceSerializer(today_record).data if today_record else None,
            }
            if permissions["hrms.attendance.manage"]:
                company_records = AttendanceRecord.objects.filter(company=company, attendance_date=today)
                attendance_widget["company_summary"] = {
                    "present": company_records.filter(status=AttendanceRecord.Status.PRESENT).values("employee_id").distinct().count(),
                    "incomplete": company_records.filter(status=AttendanceRecord.Status.INCOMPLETE).values("employee_id").distinct().count(),
                    "total_active_employees": Employee.objects.filter(company=company, employment_status=Employee.EmploymentStatus.ACTIVE).count(),
                }
            widgets["attendance"] = attendance_widget

        if permissions["hrms.leave.view"] and employee is not None:
            leave_year = _current_leave_year(company)
            for leave_type in LeaveType.objects.filter(company=company, is_active=True):
                sync_leave_balance(company=company, employee=employee, leave_type=leave_type, leave_year=leave_year)
            balances = LeaveBalance.objects.filter(
                company=company, employee=employee, leave_year=leave_year,
            ).select_related("leave_type")
            requests = LeaveRequest.objects.filter(
                company=company, employee=employee,
            ).select_related("leave_type")[:5]
            widgets["leave"] = {
                "balances": LeaveBalanceSerializer(balances, many=True).data,
                "recent_requests": LeaveRequestSerializer(requests, many=True).data,
            }
            if permissions["hrms.leave.decide"] or permissions["hrms.leave.manage"]:
                widgets["leave"]["pending_company_requests"] = LeaveRequest.objects.filter(
                    company=company, status=LeaveRequest.Status.PENDING,
                ).count()

        if permissions["hrms.holiday.view"]:
            widgets["holidays"] = list(
                CompanyHoliday.objects.filter(
                    company=company, date__gte=today,
                ).order_by("date", "name").values("id", "date", "name")[:5]
            )

        if permissions["hrms.employee.manage"]:
            widgets["hr"] = {
                "total_active_employees": Employee.objects.filter(
                    company=company, employment_status=Employee.EmploymentStatus.ACTIVE,
                ).count(),
            }
        if permissions["hrms.leave.decide"] or permissions["hrms.leave.manage"]:
            widgets.setdefault("hr", {})["pending_leave_requests"] = LeaveRequest.objects.filter(
                company=company, status=LeaveRequest.Status.PENDING,
            ).count()
        if permissions["hrms.attendance.manage"]:
            company_records = AttendanceRecord.objects.filter(company=company, attendance_date=today)
            widgets.setdefault("hr", {}).update({
                "present_employees": company_records.filter(status=AttendanceRecord.Status.PRESENT).values("employee_id").distinct().count(),
                "incomplete_attendance": company_records.filter(status=AttendanceRecord.Status.INCOMPLETE).values("employee_id").distinct().count(),
            })

        return Response({"date": today, "timezone": company.timezone, "widgets": widgets})
