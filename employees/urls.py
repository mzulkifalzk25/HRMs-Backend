from django.urls import path

from employees.api.views.designation_views import (
    DesignationDetailView,
    DesignationListCreateView,
)

app_name = "employees"

urlpatterns = [
    path("designations/", DesignationListCreateView.as_view(), name="designations"),
    path(
        "designations/<uuid:designation_id>/",
        DesignationDetailView.as_view(),
        name="designation-detail",
    ),
]
