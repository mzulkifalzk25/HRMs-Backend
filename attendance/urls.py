from django.urls import path

from attendance.api.views.record_views import (
    AttendanceDetailView,
    AttendanceListView,
    CheckInView,
    CheckOutView,
    CorrectionsView,
    MyAttendanceView,
    SummaryView,
    TodayView,
)
from attendance.api.views.request_views import (
    ApproveRequestView,
    CancelRequestView,
    CorrectionRequestListView,
    DeclineRequestView,
)

app_name = "attendance"

urlpatterns = [
    path("attendance/", AttendanceListView.as_view(), name="attendance"),
    path("attendance/me/", MyAttendanceView.as_view(), name="attendance-me"),
    path("attendance/me/today/", TodayView.as_view(), name="attendance-today"),
    path("attendance/me/check-in/", CheckInView.as_view(), name="check-in"),
    path("attendance/me/check-out/", CheckOutView.as_view(), name="check-out"),
    path("attendance/summary/", SummaryView.as_view(), name="attendance-summary"),
    path(
        "attendance/correction-requests/",
        CorrectionRequestListView.as_view(),
        name="correction-requests",
    ),
    path(
        "attendance/correction-requests/<uuid:request_id>/approve/",
        ApproveRequestView.as_view(),
        name="correction-request-approve",
    ),
    path(
        "attendance/correction-requests/<uuid:request_id>/decline/",
        DeclineRequestView.as_view(),
        name="correction-request-decline",
    ),
    path(
        "attendance/correction-requests/<uuid:request_id>/cancel/",
        CancelRequestView.as_view(),
        name="correction-request-cancel",
    ),
    path("attendance/<uuid:record_id>/", AttendanceDetailView.as_view(), name="attendance-detail"),
    path(
        "attendance/<uuid:record_id>/corrections/",
        CorrectionsView.as_view(),
        name="attendance-corrections",
    ),
]
