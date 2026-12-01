from django.urls import path

from notifications.api.views.announcement_views import (
    AnnouncementArchiveView,
    AnnouncementListCreateView,
)
from notifications.api.views.notification_views import (
    MarkAllReadView,
    MarkReadView,
    NotificationListView,
    PreferencesView,
    UnreadCountView,
)

app_name = "notifications"

urlpatterns = [
    path("notifications/", NotificationListView.as_view(), name="notifications"),
    path("notifications/unread-count/", UnreadCountView.as_view(), name="unread-count"),
    path("notifications/read-all/", MarkAllReadView.as_view(), name="read-all"),
    path("notifications/preferences/", PreferencesView.as_view(), name="preferences"),
    path(
        "notifications/<uuid:notification_id>/read/",
        MarkReadView.as_view(),
        name="notification-read",
    ),
    path("announcements/", AnnouncementListCreateView.as_view(), name="announcements"),
    path(
        "announcements/<uuid:announcement_id>/archive/",
        AnnouncementArchiveView.as_view(),
        name="announcement-archive",
    ),
]
