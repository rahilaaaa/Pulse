from concurrent.futures import ThreadPoolExecutor
from datetime import date

from django.db import close_old_connections
from django.core.exceptions import ValidationError
from django.test import TransactionTestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from pulse_plugin_hrms.models import Employee, LeaveRequest, LeaveRequestHistory, LeaveType
from pulse_plugin_hrms.services import decide_leave_request, submit_leave_request


class HRMSLeaveConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.company = Company.objects.create(name="Concurrency Co", industry="Technology", business_email="concurrency@company.example", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE)
        self.user = User.objects.create_user(email="concurrency@example.com", password="TestPassword123!")
        self.approver = User.objects.create_user(email="approver-concurrency@example.com", password="TestPassword123!")
        self.membership = CompanyMembership.objects.create(user=self.user, company=self.company, status=CompanyMembership.Status.ACTIVE)
        CompanyMembership.objects.create(user=self.approver, company=self.company, status=CompanyMembership.Status.ACTIVE)
        self.employee = Employee.objects.create(company=self.company, membership=self.membership, employee_number="EMP-C", first_name="Concurrent", joining_date=date(2026, 1, 1))
        self.leave_type = LeaveType.objects.create(company=self.company, name="Annual", annual_allocation="10.00")

    def _decide(self, request_id):
        close_old_connections()
        try:
            return decide_leave_request(request_id=request_id, company=self.company, actor=self.approver, approve=True)
        except (ValidationError, LeaveRequest.DoesNotExist):
            return None
        finally:
            close_old_connections()

    def _submit(self, start_date):
        close_old_connections()
        try:
            return submit_leave_request(company=self.company, employee=self.employee, leave_type=self.leave_type, start_date=start_date, end_date=start_date, is_half_day=False, half_day_period="", reason="Concurrent request")
        except ValidationError:
            return None
        finally:
            close_old_connections()

    def _cancel(self, request_id):
        from pulse_plugin_hrms.services import cancel_leave_request
        close_old_connections()
        try:
            return cancel_leave_request(request_id=request_id, company=self.company, actor=self.user)
        except (ValidationError, LeaveRequest.DoesNotExist):
            return None
        finally:
            close_old_connections()

    def test_concurrent_approval_of_same_request_has_one_effect(self):
        request = submit_leave_request(company=self.company, employee=self.employee, leave_type=self.leave_type, start_date=date(2026, 12, 7), end_date=date(2026, 12, 7), is_half_day=False, half_day_period="", reason="One day")
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(self._decide, [request.id, request.id]))
        request.refresh_from_db()
        self.assertEqual(request.status, LeaveRequest.Status.APPROVED)
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(LeaveRequestHistory.objects.filter(leave_request=request).count(), 2)

    def test_concurrent_requests_reserve_remaining_balance_once(self):
        self.leave_type.annual_allocation = "1.00"
        self.leave_type.save(update_fields=["annual_allocation", "updated_at"])
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(self._submit, [date(2026, 12, 7), date(2026, 12, 8)]))
        self.assertEqual(sum(result is not None for result in results), 1)
        request = LeaveRequest.objects.get(employee=self.employee)
        self.assertEqual(request.duration, 1)
        from pulse_plugin_hrms.models import LeaveBalance
        self.assertEqual(LeaveBalance.objects.get(employee=self.employee, leave_type=self.leave_type).pending_days, 1)

    def test_approval_and_cancellation_race_has_one_terminal_transition(self):
        request = submit_leave_request(company=self.company, employee=self.employee, leave_type=self.leave_type, start_date=date(2026, 12, 9), end_date=date(2026, 12, 9), is_half_day=False, half_day_period="", reason="Race")
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda action: action(request.id), [self._decide, self._cancel]))
        request.refresh_from_db()
        self.assertIn(request.status, {LeaveRequest.Status.APPROVED, LeaveRequest.Status.CANCELLED})
        self.assertEqual(sum(result is not None for result in results), 1)

    def test_repeated_cancellation_has_one_effect(self):
        request = submit_leave_request(company=self.company, employee=self.employee, leave_type=self.leave_type, start_date=date(2026, 12, 10), end_date=date(2026, 12, 10), is_half_day=False, half_day_period="", reason="Cancel")
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(self._cancel, [request.id, request.id]))
        request.refresh_from_db()
        self.assertEqual(request.status, LeaveRequest.Status.CANCELLED)
        self.assertEqual(sum(result is not None for result in results), 1)
