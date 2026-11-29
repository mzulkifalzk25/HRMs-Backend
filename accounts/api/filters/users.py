import django_filters
from django.db.models import Q, QuerySet

from accounts.domain.rules import ALL_ROLES
from accounts.models import User

STATUSES = ("invited", "active", "inactive")


class OrgUserFilter(django_filters.FilterSet):
    """`?role=`, `?status=`, `?search=` (name or email, case-insensitive)."""

    role = django_filters.ChoiceFilter(choices=[(r, r) for r in ALL_ROLES])
    status = django_filters.ChoiceFilter(choices=[(s, s) for s in STATUSES], method="by_status")
    search = django_filters.CharFilter(method="by_search")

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
