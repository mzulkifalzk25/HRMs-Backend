from rest_framework import serializers

from attendance.models import CorrectionRequestStatus


class CorrectionWriteSerializer(serializers.Serializer):
    """F7 (HR): instants with offset; `check_out_at` may be null."""

    check_in_at = serializers.DateTimeField(allow_null=True)
    check_out_at = serializers.DateTimeField(allow_null=True, required=False, default=None)
    reason = serializers.CharField(allow_blank=True)


class CorrectionRequestWriteSerializer(serializers.Serializer):
    date = serializers.DateField()
    check_in_at = serializers.DateTimeField()
    check_out_at = serializers.DateTimeField(allow_null=True, required=False, default=None)
    reason = serializers.CharField(allow_blank=True)


class DecisionWriteSerializer(serializers.Serializer):
    note = serializers.CharField(allow_null=True, allow_blank=True, required=False, default=None)


class RangeQuerySerializer(serializers.Serializer):
    from_ = serializers.DateField(required=False)
    to = serializers.DateField(required=False)

    def to_internal_value(self, data):
        data = {**data.dict(), "from_": data.get("from")} if "from" in data else data
        return super().to_internal_value(data)


class RequestListQuerySerializer(serializers.Serializer):
    scope = serializers.ChoiceField(choices=[("mine", "mine"), ("to_review", "to_review")])
    status = serializers.ChoiceField(choices=CorrectionRequestStatus.choices, required=False)
