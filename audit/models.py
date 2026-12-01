from django.conf import settings
from django.db import models

from shared.models import TenantModel


class AuditAction(models.TextChoices):
    CREATED = "created", "Created"
    UPDATED = "updated", "Updated"
    ACTIVATED = "activated", "Activated"
    DEACTIVATED = "deactivated", "Deactivated"
    CORRECTED = "corrected", "Corrected"
    APPROVED = "approved", "Approved"
    DECLINED = "declined", "Declined"
    CANCELLED = "cancelled", "Cancelled"
    ADJUSTED = "adjusted", "Adjusted"
    IMPORTED = "imported", "Imported"


class AuditEntity(models.TextChoices):
    EMPLOYEE = "employee", "Employee"
    ATTENDANCE = "attendance", "Attendance"
    LEAVE_REQUEST = "leave_request", "Leave request"
    LEAVE_BALANCE = "leave_balance", "Leave balance"
    IMPORT = "import", "Import"
    SETTINGS = "settings", "Settings"


class AppendOnlyError(Exception):
    pass


class AuditEntry(TenantModel):
    """One change, written in the same transaction as the change itself (contract L).

    Append-only: the model refuses updates and deletes, and a database trigger (migration 0002)
    refuses them too. Names are stored denormalized so entries stay readable after renames.
    """

    at = models.DateTimeField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    actor_name = models.CharField(max_length=150)
    action = models.CharField(max_length=20, choices=AuditAction.choices)
    entity = models.CharField(max_length=20, choices=AuditEntity.choices)
    entity_id = models.UUIDField()
    entity_label = models.CharField(max_length=200)
    reason = models.TextField(null=True, blank=True)  # noqa: DJ001 (null = no reason given)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["-at"]
        indexes = [
            models.Index(fields=["organization", "at"]),
            models.Index(fields=["organization", "entity", "entity_id"]),
            models.Index(fields=["actor"]),
        ]
        verbose_name_plural = "audit entries"

    def __str__(self) -> str:
        return f"{self.actor_name} {self.action} {self.entity_label}"

    def save(self, *args, **kwargs) -> None:
        if not self._state.adding:
            raise AppendOnlyError("Audit entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("Audit entries cannot be deleted.")
