from django.contrib import admin

from company_settings.models import CompanySettings, Holiday


@admin.register(CompanySettings)
class CompanySettingsAdmin(admin.ModelAdmin):
    list_display = ("organization", "company_name", "decision_rule", "review_required")


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("date", "name", "organization")
    list_filter = ("organization",)
