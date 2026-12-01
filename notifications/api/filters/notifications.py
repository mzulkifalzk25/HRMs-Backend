import django_filters
from django.db.models import QuerySet

from notifications.models import Notification, NotificationType
from shared import clock


class NotificationFilter(django_filters.FilterSet):
    """`?type=`, `?status=read|unread`, `?from=`/`?to=` (organization dates of created_at)."""

    type = django_filters.ChoiceFilter(choices=NotificationType.choices)
    status = django_filters.ChoiceFilter(
        choices=[("read", "read"), ("unread", "unread")], method="by_status"
    )
    from_ = django_filters.DateFilter(method="by_from")
    to = django_filters.DateFilter(method="by_to")

    class Meta:
        model = Notification
        fields = ["type"]

    def __init__(self, data=None, *args, **kwargs):
        if data is not None and "from" in data:
            data = data.copy()
            data["from_"] = data.get("from")
        super().__init__(data, *args, **kwargs)

    def by_status(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        return queryset.filter(read=value == "read")

    def by_from(self, queryset: QuerySet, name: str, value) -> QuerySet:
        return queryset.filter(
            created_at__gte=clock.day_start(value, self.request.user.organization)
        )

    def by_to(self, queryset: QuerySet, name: str, value) -> QuerySet:
        end = clock.day_range(value, value, self.request.user.organization)[1]
        return queryset.filter(created_at__lt=end)
