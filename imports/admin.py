from django.contrib import admin

from imports.models import ImportJob


@admin.register(ImportJob)
class ImportJobAdmin(admin.ModelAdmin):
    list_display = ("created_at", "type", "file_name", "status", "total_rows")
    list_filter = ("organization", "type", "status")
    exclude = ("cells",)
