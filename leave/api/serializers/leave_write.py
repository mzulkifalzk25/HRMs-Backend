from rest_framework import serializers

from leave.models import ActionKind, LeaveStatus, LeaveType


class BalanceQuerySerializer(serializers.Serializer):
    year = serializers.IntegerField(min_value=2000, max_value=2100, required=False)
    employee = serializers.UUIDField(required=False)


class AllocationWriteSerializer(serializers.Serializer):
    employee_id = serializers.UUIDField()
    leave_type = serializers.ChoiceField(choices=LeaveType.choices)
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    days = serializers.IntegerField(min_value=-365, max_value=365)
    reason = serializers.CharField(allow_blank=True)


class SubmitWriteSerializer(serializers.Serializer):
    """Multipart (G6): `manager_ids` repeats; `attachment` optional."""

    leave_type = serializers.ChoiceField(choices=LeaveType.choices)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    requested_days = serializers.IntegerField(min_value=0)
    reason = serializers.CharField(allow_blank=True)
    manager_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    attachment = serializers.FileField(required=False, allow_null=True)


class ActionWriteSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[c for c in ActionKind.choices if c[0] != ActionKind.CANCEL]
    )
    comment = serializers.CharField(allow_null=True, allow_blank=True, required=False)
    version = serializers.IntegerField(min_value=0)


class CancelWriteSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_null=True, allow_blank=True, required=False)
    version = serializers.IntegerField(min_value=0)


class InboxQuerySerializer(serializers.Serializer):
    tab = serializers.ChoiceField(choices=[("pending", "pending"), ("history", "history")])


STATUSES = [c for c in LeaveStatus.choices if c[0] != LeaveStatus.DRAFT]
