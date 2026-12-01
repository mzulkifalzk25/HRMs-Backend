from django.urls import path

from reports.api.views.report_views import (
    AttendanceReportView,
    DepartmentsReportView,
    EmployeesReportView,
    LeaveReportView,
)

app_name = "reports"

urlpatterns = [
    path("reports/attendance/", AttendanceReportView.as_view(), name="report-attendance"),
    path("reports/leave/", LeaveReportView.as_view(), name="report-leave"),
    path("reports/employees/", EmployeesReportView.as_view(), name="report-employees"),
    path("reports/departments/", DepartmentsReportView.as_view(), name="report-departments"),
]
