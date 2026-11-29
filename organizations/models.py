from zoneinfo import ZoneInfo

from django.db import models

from shared.models import BaseModel


class OrganizationStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    SUSPENDED = "suspended", "Suspended"


class Organization(BaseModel):
    """A customer (tenant). Created by the platform superuser in Django admin only."""

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=60, unique=True)
    contact_email = models.EmailField()
    # Attendance and leave rules use this zone (D-050 default: Pakistan time).
    timezone = models.CharField(max_length=64, default="Asia/Karachi")
    status = models.CharField(
        max_length=20, choices=OrganizationStatus.choices, default=OrganizationStatus.ACTIVE
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    @property
    def is_active(self) -> bool:
        return self.status == OrganizationStatus.ACTIVE

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)
