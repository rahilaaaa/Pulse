from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import (
    AttendanceRecord, CompanyHoliday, Department, Designation, Employee,
    LeaveBalance, LeavePolicy, LeaveRequest, LeaveType,
)
from .services import (
    calculate_leave_duration, create_employee, update_employee,
    validate_employee_relationships,
)


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        company = self.context["company"]
        qs = Department.objects.filter(company=company, name__iexact=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A department with this name already exists.")
        return value.strip()


class DesignationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Designation
        fields = ["id", "name", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        company = self.context["company"]
        qs = Designation.objects.filter(company=company, name__iexact=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A designation with this name already exists.")
        return value.strip()


class EmployeeSerializer(serializers.ModelSerializer):
    membership_id = serializers.IntegerField(source="membership.id", read_only=True, allow_null=True)
    email = serializers.EmailField(source="membership.user.email", read_only=True, allow_null=True)
    department_name = serializers.CharField(source="department.name", read_only=True, allow_null=True)
    designation_name = serializers.CharField(source="designation.name", read_only=True, allow_null=True)
    reporting_manager_name = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = [
            "id", "employee_number", "first_name", "last_name", "email",
            "membership_id", "department", "department_name", "designation",
            "designation_name", "reporting_manager", "reporting_manager_name",
            "joining_date", "employment_status", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "email", "membership_id", "department_name", "designation_name", "reporting_manager_name", "created_at", "updated_at"]

    def get_reporting_manager_name(self, obj):
        if not obj.reporting_manager:
            return None
        return f"{obj.reporting_manager.first_name} {obj.reporting_manager.last_name}".strip()


class EmployeeWriteSerializer(serializers.Serializer):
    membership_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    department_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    designation_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    reporting_manager_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    employee_number = serializers.CharField(max_length=50)
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    joining_date = serializers.DateField()
    employment_status = serializers.ChoiceField(choices=Employee.EmploymentStatus.choices, required=False, default=Employee.EmploymentStatus.ACTIVE)

    def validate_employee_number(self, value):
        qs = Employee.objects.filter(company=self.context["company"], employee_number=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An employee with this number already exists.")
        return value.strip()

    def _resolve(self, model, key):
        value = self.initial_data.get(key)
        if value in (None, ""):
            return None
        try:
            return model.objects.get(pk=value, company=self.context["company"])
        except model.DoesNotExist as exc:
            raise serializers.ValidationError({key: "Selected record does not belong to this company."}) from exc

    def validate(self, attrs):
        if "membership_id" in self.initial_data or not self.instance:
            attrs["membership"] = self._resolve_membership()
        if "department_id" in self.initial_data or not self.instance:
            attrs["department"] = self._resolve(Department, "department_id")
        if "designation_id" in self.initial_data or not self.instance:
            attrs["designation"] = self._resolve(Designation, "designation_id")
        if "reporting_manager_id" in self.initial_data or not self.instance:
            attrs["reporting_manager"] = self._resolve(Employee, "reporting_manager_id")
        department = attrs.get("department", getattr(self.instance, "department", None))
        designation = attrs.get("designation", getattr(self.instance, "designation", None))
        if department and not department.is_active:
            raise serializers.ValidationError({"department_id": "Department is inactive."})
        if designation and not designation.is_active:
            raise serializers.ValidationError({"designation_id": "Designation is inactive."})
        try:
            validate_employee_relationships(
                company=self.context["company"],
                membership=attrs.get("membership", getattr(self.instance, "membership", None)),
                department=department,
                designation=designation,
                reporting_manager=attrs.get("reporting_manager", getattr(self.instance, "reporting_manager", None)),
                employee=self.instance,
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc
        if not attrs["membership"] and not attrs.get("first_name") and not self.instance:
            raise serializers.ValidationError({"first_name": "First name is required without a membership."})
        return attrs

    def _resolve_membership(self):
        value = self.initial_data.get("membership_id")
        if value in (None, ""):
            return None
        from apps.memberships.models import CompanyMembership
        try:
            return CompanyMembership.objects.select_related("user").get(pk=value, company=self.context["company"])
        except CompanyMembership.DoesNotExist as exc:
            raise serializers.ValidationError({"membership_id": "Selected membership does not belong to this company."}) from exc

    def create(self, validated_data):
        for key in ("membership_id", "department_id", "designation_id", "reporting_manager_id"):
            validated_data.pop(key, None)
        return create_employee(company=self.context["company"], validated_data=validated_data)

    def update(self, instance, validated_data):
        for key in ("membership_id", "department_id", "designation_id", "reporting_manager_id"):
            validated_data.pop(key, None)
        return update_employee(employee=instance, validated_data=validated_data)


class AttendanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    worked_duration_seconds = serializers.IntegerField(read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = [
            "id", "employee", "employee_name", "attendance_date", "check_in_at",
            "check_out_at", "worked_duration_seconds", "status", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_employee_name(self, obj):
        return f"{obj.employee.first_name} {obj.employee.last_name}".strip()


class AttendanceCorrectionSerializer(serializers.Serializer):
    check_in_at = serializers.DateTimeField()
    check_out_at = serializers.DateTimeField(required=False, allow_null=True)
    reason = serializers.CharField(trim_whitespace=True)


class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = ["id", "name", "description", "is_paid", "annual_allocation", "requires_approval", "allow_negative_balance", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        qs = LeaveType.objects.filter(company=self.context["company"], name__iexact=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A leave type with this name already exists.")
        return value.strip()

    def validate_annual_allocation(self, value):
        if value < 0:
            raise serializers.ValidationError("Annual allocation cannot be negative.")
        return value


class LeavePolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = LeavePolicy
        fields = ["id", "leave_year_start_month", "leave_year_start_day", "exclude_weekends", "exclude_holidays", "allow_half_day", "allow_negative_balance", "allow_past_requests", "approval_required", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        month = attrs.get("leave_year_start_month", getattr(self.instance, "leave_year_start_month", 1))
        day = attrs.get("leave_year_start_day", getattr(self.instance, "leave_year_start_day", 1))
        try:
            import datetime
            datetime.date(2024, month, day)
        except (TypeError, ValueError) as exc:
            raise serializers.ValidationError({"leave_year_start_day": "Leave year start must be a valid calendar date."}) from exc
        return attrs


class CompanyHolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyHoliday
        fields = ["id", "date", "name", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_date(self, value):
        qs = CompanyHoliday.objects.filter(company=self.context["company"], date=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A holiday already exists for this date.")
        return value


class LeaveBalanceSerializer(serializers.ModelSerializer):
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    available_days = serializers.SerializerMethodField()

    class Meta:
        model = LeaveBalance
        fields = ["id", "employee", "leave_type", "leave_type_name", "leave_year", "allocated_days", "used_days", "pending_days", "available_days"]
        read_only_fields = fields

    def get_available_days(self, obj):
        return obj.available_days


class LeaveRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    history = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        fields = ["id", "employee", "employee_name", "leave_type", "leave_type_name", "start_date", "end_date", "duration", "is_half_day", "half_day_period", "reason", "status", "submitted_at", "decided_at", "decided_by", "decision_comment", "history"]
        read_only_fields = ["id", "employee", "employee_name", "leave_type_name", "duration", "status", "submitted_at", "decided_at", "decided_by", "decision_comment", "history"]

    def get_employee_name(self, obj):
        return f"{obj.employee.first_name} {obj.employee.last_name}".strip()

    def get_history(self, obj):
        return [{"previous_status": item.previous_status, "new_status": item.new_status, "comment": item.comment, "created_at": item.created_at} for item in obj.history.all()]


class LeaveRequestCreateSerializer(serializers.Serializer):
    leave_type_id = serializers.IntegerField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    is_half_day = serializers.BooleanField(default=False)
    half_day_period = serializers.ChoiceField(choices=["morning", "afternoon"], required=False, allow_blank=True, default="")
    reason = serializers.CharField()

    def validate(self, attrs):
        try:
            leave_type = LeaveType.objects.get(pk=attrs["leave_type_id"], company=self.context["company"])
        except LeaveType.DoesNotExist as exc:
            raise serializers.ValidationError({"leave_type_id": "Leave type does not belong to this company."}) from exc
        attrs.pop("leave_type_id", None)
        attrs["leave_type"] = leave_type
        return attrs


class LeaveDecisionSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, default="")
