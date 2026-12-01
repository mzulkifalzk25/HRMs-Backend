from django.urls import path

from dashboards.api.views.dashboard_views import DashboardView

app_name = "dashboards"

urlpatterns = [
    path(
        "dashboard/<slug:slug>/",
        DashboardView.as_view(),
        name="dashboard",
    ),
]
