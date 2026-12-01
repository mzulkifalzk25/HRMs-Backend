from django.urls import path

from imports.api.views.import_views import (
    ImportDetailView,
    ImportDryRunView,
    ImportExecuteView,
    ImportListCreateView,
    ImportRowsView,
)

app_name = "imports"

urlpatterns = [
    path("imports/", ImportListCreateView.as_view(), name="imports"),
    path("imports/<uuid:job_id>/", ImportDetailView.as_view(), name="import-detail"),
    path("imports/<uuid:job_id>/rows/", ImportRowsView.as_view(), name="import-rows"),
    path("imports/<uuid:job_id>/dry-run/", ImportDryRunView.as_view(), name="import-dry-run"),
    path("imports/<uuid:job_id>/execute/", ImportExecuteView.as_view(), name="import-execute"),
]
