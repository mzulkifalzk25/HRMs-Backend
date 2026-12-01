from django.urls import path

from company_settings.api.views.settings_views import (
    AllocationSettingsView,
    ApprovalSettingsView,
    CompanySettingsView,
    HolidayDetailView,
    HolidayListView,
    SettingsView,
)

app_name = "company_settings"

urlpatterns = [
    path("settings/", SettingsView.as_view(), name="settings"),
    path("settings/company/", CompanySettingsView.as_view(), name="settings-company"),
    path(
        "settings/leave-allocation/",
        AllocationSettingsView.as_view(),
        name="settings-leave-allocation",
    ),
    path("settings/approvals/", ApprovalSettingsView.as_view(), name="settings-approvals"),
    path("settings/holidays/", HolidayListView.as_view(), name="settings-holidays"),
    path(
        "settings/holidays/<uuid:holiday_id>/",
        HolidayDetailView.as_view(),
        name="settings-holiday-detail",
    ),
]
