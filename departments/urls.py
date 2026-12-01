from django.urls import path

from departments.api.views.department_views import DepartmentDetailView, DepartmentListCreateView

app_name = "departments"

urlpatterns = [
    path("departments/", DepartmentListCreateView.as_view(), name="departments"),
    path(
        "departments/<uuid:department_id>/",
        DepartmentDetailView.as_view(),
        name="department-detail",
    ),
]
