from django.urls import path

from leave.api.views.leave_views import (
    AllocationView,
    BalancesView,
    InboxView,
    LedgerView,
    MyRequestsView,
    RequestActionView,
    RequestCancelView,
    RequestDetailView,
    RequestListCreateView,
    RoutePreviewView,
    SummaryView,
)

app_name = "leave"

urlpatterns = [
    path("leave/balances/", BalancesView.as_view(), name="balances"),
    path("leave/ledger/", LedgerView.as_view(), name="ledger"),
    path("leave/allocations/", AllocationView.as_view(), name="allocations"),
    path("leave/route/", RoutePreviewView.as_view(), name="route"),
    path("leave/requests/", RequestListCreateView.as_view(), name="requests"),
    path("leave/requests/me/", MyRequestsView.as_view(), name="requests-me"),
    path("leave/requests/<uuid:request_id>/", RequestDetailView.as_view(), name="request-detail"),
    path(
        "leave/requests/<uuid:request_id>/actions/",
        RequestActionView.as_view(),
        name="request-actions",
    ),
    path(
        "leave/requests/<uuid:request_id>/cancel/",
        RequestCancelView.as_view(),
        name="request-cancel",
    ),
    path("leave/approvals/", InboxView.as_view(), name="approvals"),
    path("leave/summary/", SummaryView.as_view(), name="summary"),
]
