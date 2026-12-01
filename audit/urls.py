from django.urls import path

from audit.api.views.audit_views import AuditActorsView, AuditListView

app_name = "audit"

urlpatterns = [
    path("audit/", AuditListView.as_view(), name="audit"),
    path("audit/actors/", AuditActorsView.as_view(), name="audit-actors"),
]
