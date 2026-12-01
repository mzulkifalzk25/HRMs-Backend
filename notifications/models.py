from django.conf import settings
from django.db import models

from shared.models import BaseModel, TenantModel


class NotificationType(models.TextChoices):
    LEAVE_SUBMITTED = "leave_submitted", "Leave submitted"
    APPROVAL_REQUIRED = "approval_required", "Approval required"
    LEAVE_APPROVED = "leave_approved", "Leave approved"
    LEAVE_DECLINED = "leave_declined", "Leave declined"
    LEAVE_CANCELLED = "leave_cancelled", "Leave cancelled"
    CORRECTION_DECIDED = "correction_decided", "Correction decided"
    ATTENDANCE_REMINDER = "attendance_reminder", "Attendance reminder"
    ANNOUNCEMENT = "announcement", "Announcement"


class Notification(TenantModel):
    """An in-app notification for one person (H.1). `source_*` link back to the cause; not
    returned. `dedupe_key` makes "once per day/record" reminders idempotent."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=24, choices=NotificationType.choices)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True, default="")
    link = models.CharField(max_length=300, blank=True, default="")
    actor_name = models.CharField(max_length=150, blank=True, default="")
    source_type = models.CharField(max_length=40, blank=True, default="")
    source_id = models.UUIDField(null=True, blank=True)
    read = models.BooleanField(default=False)
    dedupe_key = models.CharField(max_length=120, null=True, blank=True)  # noqa: DJ001

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "dedupe_key"],
                condition=models.Q(dedupe_key__isnull=False),
                name="notification_dedupe_per_recipient",
            )
        ]
        indexes = [models.Index(fields=["recipient", "read", "created_at"])]

    def __str__(self) -> str:
        return self.title


class NotificationPreference(BaseModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preference"
    )
    muted = models.JSONField(default=list)

    def __str__(self) -> str:
        return f"Preferences of {self.user}"


class AudienceKind(models.TextChoices):
    EVERYONE = "everyone", "Everyone"
    DEPARTMENTS = "departments", "Departments"
    TEAMS = "teams", "Teams"


class Announcement(TenantModel):
    title = models.CharField(max_length=120)
    body = models.TextField()
    audience_kind = models.CharField(max_length=12, choices=AudienceKind.choices)
    departments = models.ManyToManyField("departments.Department", blank=True, related_name="+")
    teams = models.ManyToManyField("teams.Team", blank=True, related_name="+")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="announcements"
    )
    expires_on = models.DateField(null=True, blank=True)
    archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["organization", "archived", "expires_on"])]

    def __str__(self) -> str:
        return self.title
