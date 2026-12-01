from rest_framework import serializers

from accounts.models import User
from accounts.queries import employee_summary


class UserReadSerializer(serializers.ModelSerializer):
    """The session user (C.2): identity, role and display names of the employee record."""

    employee_code = serializers.SerializerMethodField()
    designation = serializers.SerializerMethodField()
    department = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "employee_code",
            "designation",
            "department",
            "must_change_password",
        ]
        read_only_fields = fields

    def _summary(self, user: User) -> dict[str, str | None]:
        cache = self.context.setdefault("_employee_summary", {})
        if user.pk not in cache:
            cache[user.pk] = employee_summary(user)
        return cache[user.pk]

    def get_employee_code(self, user: User) -> str | None:
        return self._summary(user)["employee_code"]

    def get_designation(self, user: User) -> str | None:
        return self._summary(user)["designation"]

    def get_department(self, user: User) -> str | None:
        return self._summary(user)["department"]
