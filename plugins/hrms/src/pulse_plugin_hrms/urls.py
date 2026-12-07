
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.urls import path


from apps.memberships.permissions.company_access import HasActiveCompany
from apps.company_modules.permissions import HasInstalledModule
from .views import (
    EmployeeCollectionView, EmployeeDetailView, MyEmployeeView,
    EligibleMembershipListView, LinkEmployeeMembershipView,
    DepartmentListView, DepartmentDetailView,
    DesignationListView, DesignationDetailView,
    AttendanceCheckInView, AttendanceCheckOutView, AttendanceSelfView,
    AttendanceListView, AttendanceDetailView, AttendanceCorrectionView,
    AttendanceSummaryView,
    LeaveTypeListView, LeaveTypeDetailView, LeavePolicyView,
    LeaveBalanceListView, LeaveBalanceMeView, LeaveRequestListView,
    LeaveRequestDetailView, LeaveDecisionView, LeaveCancelView,
    HolidayListView, HolidayDetailView, HRMSDashboardView,
)


class HRMSHomeView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        HasInstalledModule,
    ]

    module_key = "hrms"

    def get(self, request):
        return Response({
            "module": "HRMS",
            "status": "available",
            "company": {
                "id": request.company.id,
                "name": request.company.name,
            },
        })


urlpatterns = [
    path("", HRMSHomeView.as_view(), name="hrms-home"),
    path("dashboard/", HRMSDashboardView.as_view(), name="hrms-dashboard"),
    path("employees/", EmployeeCollectionView.as_view(), name="hrms-employees"),
    path("employees/me/", MyEmployeeView.as_view(), name="hrms-my-employee"),
    path("employees/<int:pk>/", EmployeeDetailView.as_view(), name="hrms-employee-detail"),
    path("employees/<int:pk>/link-membership/", LinkEmployeeMembershipView.as_view(), name="hrms-link-membership"),
    path("eligible-memberships/", EligibleMembershipListView.as_view(), name="hrms-eligible-memberships"),
    path("departments/", DepartmentListView.as_view(), name="hrms-departments"),
    path("departments/<int:pk>/", DepartmentDetailView.as_view(), name="hrms-department-detail"),
    path("designations/", DesignationListView.as_view(), name="hrms-designations"),
    path("designations/<int:pk>/", DesignationDetailView.as_view(), name="hrms-designation-detail"),
    path("attendance/check-in/", AttendanceCheckInView.as_view(), name="hrms-attendance-check-in"),
    path("attendance/check-out/", AttendanceCheckOutView.as_view(), name="hrms-attendance-check-out"),
    path("attendance/me/", AttendanceSelfView.as_view(), name="hrms-attendance-me"),
    path("attendance/summary/", AttendanceSummaryView.as_view(), name="hrms-attendance-summary"),
    path("attendance/<int:pk>/correct/", AttendanceCorrectionView.as_view(), name="hrms-attendance-correct"),
    path("attendance/<int:pk>/", AttendanceDetailView.as_view(), name="hrms-attendance-detail"),
    path("attendance/", AttendanceListView.as_view(), name="hrms-attendance"),
    path("leave/types/", LeaveTypeListView.as_view(), name="hrms-leave-types"),
    path("leave/types/<int:pk>/", LeaveTypeDetailView.as_view(), name="hrms-leave-type-detail"),
    path("leave/policy/", LeavePolicyView.as_view(), name="hrms-leave-policy"),
    path("leave/balances/", LeaveBalanceListView.as_view(), name="hrms-leave-balances"),
    path("leave/balances/me/", LeaveBalanceMeView.as_view(), name="hrms-leave-balances-me"),
    path("leave/requests/", LeaveRequestListView.as_view(), name="hrms-leave-requests"),
    path("leave/requests/<int:pk>/", LeaveRequestDetailView.as_view(), name="hrms-leave-request-detail"),
    path("leave/requests/<int:pk>/cancel/", LeaveCancelView.as_view(), name="hrms-leave-cancel"),
    path("leave/requests/<int:pk>/<str:action>/", LeaveDecisionView.as_view(), name="hrms-leave-decision"),
    path("holidays/", HolidayListView.as_view(), name="hrms-holidays"),
    path("holidays/<int:pk>/", HolidayDetailView.as_view(), name="hrms-holiday-detail"),
]
