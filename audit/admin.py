from django.contrib import admin

from audit.models import AuditEntry


@admin.register(AuditEntry)
class AuditEntryAdmin(admin.ModelAdmin):
    """Read-only in admin as well."""

    list_display = ("at", "actor_name", "action", "entity", "entity_label", "organization")
    list_filter = ("organization", "action", "entity")
    search_fields = ("actor_name", "entity_label")

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False
