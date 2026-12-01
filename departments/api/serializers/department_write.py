from rest_framework import serializers

from departments.domain.rules import CODE_MAX_LENGTH, CODE_PATTERN, NAME_MAX_LENGTH, NAME_MIN_LENGTH
from departments.models import DepartmentStatus


def _code_field() -> serializers.CharField:
    return serializers.CharField(
        max_length=CODE_MAX_LENGTH, required=False, allow_null=True, allow_blank=True
    )


def _validate_code(value: str | None) -> str | None:
    if value and not CODE_PATTERN.match(value.strip()):
        raise serializers.ValidationError("Use letters, digits and hyphens only.")
    return value


class DepartmentCreateWriteSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=NAME_MIN_LENGTH, max_length=NAME_MAX_LENGTH)
    code = _code_field()

    def validate_code(self, value):
        return _validate_code(value)


class DepartmentUpdateWriteSerializer(serializers.Serializer):
    """PATCH: any of name, code, status (`{"status": "inactive"}` deactivates)."""

    name = serializers.CharField(
        min_length=NAME_MIN_LENGTH, max_length=NAME_MAX_LENGTH, required=False
    )
    code = _code_field()
    status = serializers.ChoiceField(choices=DepartmentStatus.choices, required=False)

    def validate_code(self, value):
        return _validate_code(value)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Send at least one field to change.")
        return attrs
