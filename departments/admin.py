from django.contrib import admin

from departments.models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "status", "organization")
    list_filter = ("organization", "status")
    search_fields = ("name", "code")
