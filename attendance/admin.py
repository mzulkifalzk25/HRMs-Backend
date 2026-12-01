from django.contrib import admin

from attendance.models import AttendanceCorrectionRequest, AttendanceRecord


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("date", "employee", "check_in_at", "check_out_at", "check_in_status")
    list_filter = ("organization", "check_in_status", "corrected")
    date_hierarchy = "date"


@admin.register(AttendanceCorrectionRequest)
class AttendanceCorrectionRequestAdmin(admin.ModelAdmin):
    list_display = ("date", "employee", "status", "submitted_at")
    list_filter = ("organization", "status")
