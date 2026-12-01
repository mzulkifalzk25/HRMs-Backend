from django.contrib import admin

from leave.models import LeaveLedgerEntry, LeaveRequest


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ("employee", "leave_type", "start_date", "end_date", "status", "submitted_at")
    list_filter = ("organization", "status", "leave_type")


@admin.register(LeaveLedgerEntry)
class LeaveLedgerEntryAdmin(admin.ModelAdmin):
    list_display = ("employee", "leave_type", "year", "kind", "days", "at")
    list_filter = ("organization", "kind", "leave_type", "year")
