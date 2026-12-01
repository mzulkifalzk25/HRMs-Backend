import django_filters
from django.db.models import F, QuerySet

from attendance.models import AttendanceRecord, CheckInStatus
from shared import clock

FILTERS = [("late", "late"), ("incomplete", "incomplete"), ("corrected", "corrected")]


class AttendanceRecordFilter(django_filters.FilterSet):
    """F5: `from`, `to` (inclusive), `employee`, `department`, `team`, `filter`."""

    from_ = django_filters.DateFilter(field_name="date", lookup_expr="gte")
    to = django_filters.DateFilter(field_name="date", lookup_expr="lte")
    employee = django_filters.UUIDFilter(field_name="employee_id")
    department = django_filters.UUIDFilter(field_name="employee__user__department_id")
    team = django_filters.UUIDFilter(field_name="employee__teams__id")
    filter = django_filters.ChoiceFilter(choices=FILTERS, method="by_filter")

    class Meta:
        model = AttendanceRecord
        fields: list[str] = []

    def __init__(self, data=None, *args, **kwargs):
        if data is not None and "from" in data:
            data = data.copy()
            data["from_"] = data.get("from")
        super().__init__(data, *args, **kwargs)

    def by_filter(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        if value == "late":
            return queryset.filter(check_in_status=CheckInStatus.LATE)
        if value == "corrected":
            return queryset.filter(corrected=True)
        today = clock.local_today(self.request.user.organization)
        return queryset.filter(check_in_at__isnull=False, check_out_at__isnull=True, date__lt=today)

    @property
    def qs(self):
        return super().qs.order_by(
            "-date", F("employee__user__first_name"), "employee__user__last_name", "pk"
        )
