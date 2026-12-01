import django_filters
from django.db.models import QuerySet

from audit.models import AuditAction, AuditEntity, AuditEntry
from shared import clock


class AuditEntryFilter(django_filters.FilterSet):
    """`?actor=`, `?action=`, `?entity=`, `?from=`/`?to=` (inclusive organization dates),
    `?ordering=-at|at`."""

    actor = django_filters.UUIDFilter(field_name="actor_id")
    action = django_filters.ChoiceFilter(choices=AuditAction.choices)
    entity = django_filters.ChoiceFilter(choices=AuditEntity.choices)
    from_ = django_filters.DateFilter(method="by_from", label="from")
    to = django_filters.DateFilter(method="by_to")
    ordering = django_filters.ChoiceFilter(
        choices=[("-at", "newest first"), ("at", "oldest first")], method="by_ordering"
    )

    class Meta:
        model = AuditEntry
        fields = ["actor", "action", "entity"]

    def __init__(self, data=None, *args, **kwargs):
        if data is not None and "from" in data:
            data = data.copy()
            data["from_"] = data.get("from")
        super().__init__(data, *args, **kwargs)

    def _organization(self):
        return self.request.user.organization

    def by_from(self, queryset: QuerySet, name: str, value) -> QuerySet:
        return queryset.filter(at__gte=clock.day_start(value, self._organization()))

    def by_to(self, queryset: QuerySet, name: str, value) -> QuerySet:
        return queryset.filter(at__lt=clock.day_range(value, value, self._organization())[1])

    def by_ordering(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        return queryset.order_by(value, "id")
