from rest_framework import serializers

from accounts.domain.rules import account_status, user_status
from employees.models import Employee


def _ids(items) -> list[str]:
    return sorted(str(i.pk) for i in items)


def _account(employee: Employee) -> str:
    has_invitation = getattr(employee, "has_invitation", None)
    if has_invitation is None:
        has_invitation = employee.user.invitation_tokens.exists()
    return account_status(employee.user, has_invitation)


class EmployeeReadSerializer(serializers.ModelSerializer):
    """The profile (D.3). Identity, role, department and status come from the account."""

    id = serializers.CharField(source="pk", read_only=True)
    first_name = serializers.CharField(source="user.first_name")
    last_name = serializers.CharField(source="user.last_name")
    email = serializers.EmailField(source="user.email")
    phone = serializers.SerializerMethodField()
    role = serializers.CharField(source="user.role")
    department_id = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    manager_ids = serializers.SerializerMethodField()
    team_ids = serializers.SerializerMethodField()
    project_ids = serializers.SerializerMethodField()
    deactivation_reason = serializers.SerializerMethodField()
    account = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_code",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
            "department_id",
            "designation_id",
            "joining_date",
            "status",
            "manager_ids",
            "team_ids",
            "project_ids",
            "deactivation_reason",
            "account",
        ]
        read_only_fields = fields

    def get_account(self, employee: Employee) -> str:
        return _account(employee)

    def get_phone(self, employee: Employee) -> str | None:
        return employee.phone or None

    def get_department_id(self, employee: Employee) -> str | None:
        return str(employee.user.department_id) if employee.user.department_id else None

    def get_status(self, employee: Employee) -> str:
        return user_status(employee.user)

    def get_manager_ids(self, employee: Employee) -> list[str]:
        return _ids(employee.managers.all())

    def get_team_ids(self, employee: Employee) -> list[str]:
        return _ids(employee.teams.all())

    def get_project_ids(self, employee: Employee) -> list[str]:
        return _ids(employee.projects.all())

    def get_deactivation_reason(self, employee: Employee) -> str | None:
        return employee.deactivation_reason or None


class EmployeeListItemSerializer(serializers.ModelSerializer):
    """A directory row (D.2), names resolved."""

    id = serializers.CharField(source="pk", read_only=True)
    first_name = serializers.CharField(source="user.first_name")
    last_name = serializers.CharField(source="user.last_name")
    email = serializers.EmailField(source="user.email")
    role = serializers.CharField(source="user.role")
    status = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()
    designation_title = serializers.SerializerMethodField()
    manager_names = serializers.SerializerMethodField()
    account = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_code",
            "first_name",
            "last_name",
            "email",
            "role",
            "status",
            "department_name",
            "designation_title",
            "manager_names",
            "joining_date",
            "account",
        ]
        read_only_fields = fields

    def get_account(self, employee: Employee) -> str:
        return _account(employee)

    def get_status(self, employee: Employee) -> str:
        return user_status(employee.user)

    def get_department_name(self, employee: Employee) -> str | None:
        return employee.user.department.name if employee.user.department else None

    def get_designation_title(self, employee: Employee) -> str | None:
        return employee.designation.title if employee.designation else None

    def get_manager_names(self, employee: Employee) -> list[str]:
        return sorted(m.user.full_name for m in employee.managers.all())


class ReportingLineReadSerializer(serializers.ModelSerializer):
    """Org chart and pickers (D.7)."""

    id = serializers.CharField(source="pk", read_only=True)
    name = serializers.CharField(source="user.full_name")
    designation = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()
    role = serializers.CharField(source="user.role")
    status = serializers.SerializerMethodField()
    manager_ids = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = ["id", "name", "designation", "department_name", "role", "status", "manager_ids"]
        read_only_fields = fields

    def get_designation(self, employee: Employee) -> str | None:
        return employee.designation.title if employee.designation else None

    def get_department_name(self, employee: Employee) -> str | None:
        return employee.user.department.name if employee.user.department else None

    def get_status(self, employee: Employee) -> str:
        return user_status(employee.user)

    def get_manager_ids(self, employee: Employee) -> list[str]:
        return _ids(employee.managers.all())
