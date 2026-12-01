from rest_framework import serializers

from employees.domain.rules import DESIGNATION_TITLE_MAX_LENGTH, DESIGNATION_TITLE_MIN_LENGTH
from employees.models import DesignationStatus


class DesignationCreateWriteSerializer(serializers.Serializer):
    title = serializers.CharField(
        min_length=DESIGNATION_TITLE_MIN_LENGTH, max_length=DESIGNATION_TITLE_MAX_LENGTH
    )


class DesignationUpdateWriteSerializer(serializers.Serializer):
    """PATCH: title and/or status (`{"status": "inactive"}` deactivates)."""

    title = serializers.CharField(
        min_length=DESIGNATION_TITLE_MIN_LENGTH,
        max_length=DESIGNATION_TITLE_MAX_LENGTH,
        required=False,
    )
    status = serializers.ChoiceField(choices=DesignationStatus.choices, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Send at least one field to change.")
        return attrs
