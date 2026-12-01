import django_filters
from django.db.models import Q, QuerySet

from accounts.models import Role
from employees.models import Employee

STATUSES = ("invited", "active", "inactive")
ORDERING = {
    "last_name": ("user__last_name", "user__first_name"),
    "-last_name": ("-user__last_name", "-user__first_name"),
    "joining_date": ("joining_date", "user__last_name"),
    "-joining_date": ("-joining_date", "user__last_name"),
    "employee_code": ("employee_code",),
    "-employee_code": ("-employee_code",),
}


class EmployeeFilter(django_filters.FilterSet):
    """Directory filters (D.2): search, department, team, role, status, manager, ordering."""

    search = django_filters.CharFilter(method="by_search")
    department = django_filters.UUIDFilter(field_name="user__department_id")
    team = django_filters.UUIDFilter(field_name="teams__id")
    role = django_filters.ChoiceFilter(field_name="user__role", choices=Role.choices)
    status = django_filters.ChoiceFilter(choices=[(s, s) for s in STATUSES], method="by_status")
    manager = django_filters.UUIDFilter(field_name="managers__pk")
    account = django_filters.ChoiceFilter(
        choices=[(a, a) for a in ("none", "invited", "active")], method="by_account"
    )
    ordering = django_filters.ChoiceFilter(choices=[(k, k) for k in ORDERING], method="by_ordering")

    class Meta:
        model = Employee
        fields: list[str] = []

    def by_search(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        text = value.strip()
        return queryset.filter(
            Q(user__first_name__icontains=text)
            | Q(user__last_name__icontains=text)
            | Q(user__email__icontains=text)
            | Q(employee_code__icontains=text)
        )

    def by_status(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        if value == "inactive":
            return queryset.filter(user__deactivated_at__isnull=False)
        return queryset.filter(user__deactivated_at__isnull=True, user__is_active=value == "active")

    def by_account(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        """`none`: no login yet; `invited`: credentials sent, not used; `active`: own password."""
        usable = ~Q(user__password__startswith="!")
        temporary = Q(user__must_change_password=True)
        if value == "active":
            return queryset.filter(usable & ~temporary)
        if value == "invited":
            return queryset.filter(temporary | (~usable & Q(has_invitation=True)))
        return queryset.filter(~usable, ~temporary, has_invitation=False)

    def by_ordering(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        return queryset.order_by(*ORDERING[value], "pk")
