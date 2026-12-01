from rest_framework import serializers

from attendance.domain.services.requests import allowed_actions
from attendance.models import AttendanceCorrection, AttendanceCorrectionRequest, AttendanceRecord


class AttendanceRecordReadSerializer(serializers.ModelSerializer):
    """F.2: computed values come from the server; `overtime_ms` null while open."""

    employee_name = serializers.CharField(source="employee.user.full_name")
    department_name = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceRecord
        fields = [
            "id",
            "employee_id",
            "employee_name",
            "department_name",
            "date",
            "check_in_at",
            "check_out_at",
            "check_in_status",
            "check_out_status",
            "duration_ms",
            "overtime_ms",
            "corrected",
        ]
        read_only_fields = fields

    def get_department_name(self, record: AttendanceRecord) -> str | None:
        department = record.employee.user.department
        return department.name if department else None


class TodayReadSerializer(serializers.Serializer):
    date = serializers.DateField()
    record = AttendanceRecordReadSerializer(allow_null=True)


class CorrectionReadSerializer(serializers.ModelSerializer):
    record_id = serializers.CharField()
    at = serializers.DateTimeField(source="created_at")
    before = serializers.SerializerMethodField()
    after = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceCorrection
        fields = ["id", "record_id", "actor_name", "at", "reason", "before", "after"]
        read_only_fields = fields

    def _times(self, check_in, check_out) -> dict:
        field = serializers.DateTimeField()
        return {
            "check_in_at": field.to_representation(check_in) if check_in else None,
            "check_out_at": field.to_representation(check_out) if check_out else None,
        }

    def get_before(self, correction: AttendanceCorrection) -> dict:
        return self._times(correction.before_check_in_at, correction.before_check_out_at)

    def get_after(self, correction: AttendanceCorrection) -> dict:
        return self._times(correction.after_check_in_at, correction.after_check_out_at)


class SummaryReadSerializer(serializers.Serializer):
    date = serializers.DateField()
    total = serializers.IntegerField()
    present = serializers.IntegerField()
    late = serializers.IntegerField()
    on_leave = serializers.IntegerField()
    not_checked_in = serializers.IntegerField()
    absent = serializers.IntegerField()
    incomplete = serializers.IntegerField()


class CorrectionRequestReadSerializer(serializers.ModelSerializer):
    """F10-F14 object; `allowed_actions` is computed for the caller (context `viewer`)."""

    employee_name = serializers.CharField(source="employee.user.full_name")
    current = serializers.SerializerMethodField()
    requested = serializers.SerializerMethodField()
    decider_names = serializers.SerializerMethodField()
    decided_by_name = serializers.SerializerMethodField()
    decision_note = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceCorrectionRequest
        fields = [
            "id",
            "employee_id",
            "employee_name",
            "date",
            "current",
            "requested",
            "reason",
            "status",
            "submitted_at",
            "decider_names",
            "decided_at",
            "decided_by_name",
            "decision_note",
            "allowed_actions",
        ]
        read_only_fields = fields

    def _times(self, check_in, check_out) -> dict:
        field = serializers.DateTimeField()
        return {
            "check_in_at": field.to_representation(check_in) if check_in else None,
            "check_out_at": field.to_representation(check_out) if check_out else None,
        }

    def get_current(self, request: AttendanceCorrectionRequest) -> dict:
        return self._times(request.current_check_in_at, request.current_check_out_at)

    def get_requested(self, request: AttendanceCorrectionRequest) -> dict:
        return self._times(request.requested_check_in_at, request.requested_check_out_at)

    def get_decider_names(self, request: AttendanceCorrectionRequest) -> list[str]:
        return sorted(d.user.full_name for d in request.deciders.all())

    def get_decided_by_name(self, request: AttendanceCorrectionRequest) -> str | None:
        return request.decided_by.user.full_name if request.decided_by else None

    def get_decision_note(self, request: AttendanceCorrectionRequest) -> str | None:
        return request.decision_note or None

    def get_allowed_actions(self, request: AttendanceCorrectionRequest) -> list[str]:
        return allowed_actions(self.context["viewer"], request)
