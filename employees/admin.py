from django.contrib import admin

from employees.models import Designation, Employee


@admin.register(Designation)
class DesignationAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "organization")
    list_filter = ("organization", "status")
    search_fields = ("title",)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("employee_code", "user", "designation", "joining_date", "organization")
    list_filter = ("organization",)
    search_fields = ("employee_code", "user__email", "user__first_name", "user__last_name")
    filter_horizontal = ("managers",)
