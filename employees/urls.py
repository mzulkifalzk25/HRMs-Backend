from django.urls import path

from employees.api.views.designation_views import (
    DesignationDetailView,
    DesignationListCreateView,
)
from employees.api.views.employee_views import (
    CreateAccountsView,
    EmployeeActivateView,
    EmployeeDeactivateView,
    EmployeeDetailView,
    EmployeeListCreateView,
    ReportingLinesView,
)

app_name = "employees"

urlpatterns = [
    path("designations/", DesignationListCreateView.as_view(), name="designations"),
    path(
        "designations/<uuid:designation_id>/",
        DesignationDetailView.as_view(),
        name="designation-detail",
    ),
    path("employees/", EmployeeListCreateView.as_view(), name="employees"),
    path("employees/accounts/", CreateAccountsView.as_view(), name="employee-accounts"),
    path("employees/reporting-lines/", ReportingLinesView.as_view(), name="reporting-lines"),
    path("employees/<uuid:employee_id>/", EmployeeDetailView.as_view(), name="employee-detail"),
    path(
        "employees/<uuid:employee_id>/deactivate/",
        EmployeeDeactivateView.as_view(),
        name="employee-deactivate",
    ),
    path(
        "employees/<uuid:employee_id>/activate/",
        EmployeeActivateView.as_view(),
        name="employee-activate",
    ),
]
