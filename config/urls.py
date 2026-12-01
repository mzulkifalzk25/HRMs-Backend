from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from config.views import HealthView

api_v1 = [
    path("health/", HealthView.as_view(), name="health"),
    path("", include("accounts.urls")),
    path("", include("departments.urls")),
    path("", include("employees.urls")),
    path("", include("teams.urls")),
    path("", include("projects.urls")),
    path("", include("audit.urls")),
    path("", include("company_settings.urls")),
    path("", include("notifications.urls")),
    path("", include("attendance.urls")),
    path("", include("leave.urls")),
    path("", include("imports.urls")),
    path("", include("reports.urls")),
    path("", include("dashboards.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
]

if settings.DEBUG:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    ]
