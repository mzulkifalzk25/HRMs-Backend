from rest_framework import serializers

from accounts.models import Role
from employees.domain.rules import DEACTIVATION_REASON_MIN_LENGTH, NAME_MAX_LENGTH, PHONE_PATTERN


def _uuid_list() -> serializers.ListField:
    return serializers.ListField(child=serializers.UUIDField(), required=False)


class EmployeeWriteSerializer(serializers.Serializer):
    """POST (all required except phone and the lists) and PATCH (partial: changed fields only;
    lists replace the whole list)."""

    first_name = serializers.CharField(max_length=NAME_MAX_LENGTH)
    last_name = serializers.CharField(max_length=NAME_MAX_LENGTH)
    email = serializers.EmailField()
    phone = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    role = serializers.ChoiceField(choices=Role.choices)
    department_id = serializers.UUIDField()
    designation_id = serializers.UUIDField()
    joining_date = serializers.DateField()
    manager_ids = _uuid_list()
    team_ids = _uuid_list()
    project_ids = _uuid_list()

    def validate_first_name(self, value: str) -> str:
        return value.strip()

    def validate_last_name(self, value: str) -> str:
        return value.strip()

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate_phone(self, value: str | None) -> str | None:
        value = (value or "").strip()
        if value and not PHONE_PATTERN.match(value):
            raise serializers.ValidationError("Enter a valid phone number.")
        return value or None

    def validate(self, attrs):
        if self.partial and not attrs:
            raise serializers.ValidationError("Send at least one field to change.")
        if not self.partial:
            for key in ("manager_ids", "team_ids", "project_ids"):
                attrs.setdefault(key, [])
        return attrs


class EmployeeDeactivateWriteSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=DEACTIVATION_REASON_MIN_LENGTH, trim_whitespace=True)


class CreateAccountsWriteSerializer(serializers.Serializer):
    """Either `employee_ids` or `all_without_account: true`."""

    employee_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, max_length=5000
    )
    all_without_account = serializers.BooleanField(default=False)
    resend = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if not attrs.get("employee_ids") and not attrs["all_without_account"]:
            raise serializers.ValidationError(
                "Choose employees, or set all_without_account to true."
            )
        return attrs
