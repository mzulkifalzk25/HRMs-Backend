import django_filters
from django.db.models import QuerySet

from leave.models import LeaveRequest, LeaveStatus, LeaveType


class LeaveRequestFilter(django_filters.FilterSet):
    """G7: `status`, `leave_type`, `department`, `employee`, `from`/`to` (overlapping)."""

    status = django_filters.ChoiceFilter(choices=LeaveStatus.choices)
    leave_type = django_filters.ChoiceFilter(choices=LeaveType.choices)
    department = django_filters.UUIDFilter(field_name="employee__user__department_id")
    employee = django_filters.UUIDFilter(field_name="employee_id")
    from_ = django_filters.DateFilter(field_name="end_date", lookup_expr="gte")
    to = django_filters.DateFilter(field_name="start_date", lookup_expr="lte")

    class Meta:
        model = LeaveRequest
        fields: list[str] = []

    def __init__(self, data=None, *args, **kwargs):
        if data is not None and "from" in data:
            data = data.copy()
            data["from_"] = data.get("from")
        super().__init__(data, *args, **kwargs)

    @property
    def qs(self) -> QuerySet:
        return super().qs.order_by("-start_date", "pk")
