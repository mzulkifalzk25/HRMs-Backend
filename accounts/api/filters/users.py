import django_filters
from django.db.models import Q, QuerySet

from accounts.models import Role, User

STATUSES = ("invited", "active", "inactive")


class OrgUserFilter(django_filters.FilterSet):
    """`?role=`, `?status=`, `?department=`, `?search=` (name or email, case-insensitive)."""

    role = django_filters.ChoiceFilter(choices=Role.choices)
    status = django_filters.ChoiceFilter(choices=[(s, s) for s in STATUSES], method="by_status")
    search = django_filters.CharFilter(method="by_search")
    department = django_filters.UUIDFilter(field_name="department_id")

    class Meta:
        model = User
        fields = ["role"]

    def by_status(self, queryset: QuerySet[User], name: str, value: str) -> QuerySet[User]:
        if value == "inactive":
            return queryset.filter(deactivated_at__isnull=False)
        return queryset.filter(deactivated_at__isnull=True, is_active=value == "active")

    def by_search(self, queryset: QuerySet[User], name: str, value: str) -> QuerySet[User]:
        text = value.strip()
        return queryset.filter(
            Q(first_name__icontains=text) | Q(last_name__icontains=text) | Q(email__icontains=text)
        )
