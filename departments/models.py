from django.db import models
from django.db.models.functions import Lower

from shared.models import TenantModel


class DepartmentStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    INACTIVE = "inactive", "Inactive"


class Department(TenantModel):
    """An organization's own department (data, not code). Each user belongs to one."""

    name = models.CharField(max_length=80)
    code = models.CharField(max_length=12, null=True, blank=True)  # noqa: DJ001 (null = no code)
    status = models.CharField(
        max_length=10, choices=DepartmentStatus.choices, default=DepartmentStatus.ACTIVE
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                "organization", Lower("name"), name="department_name_unique_per_organization"
            ),
            models.UniqueConstraint(
                fields=["organization", "code"],
                condition=models.Q(code__isnull=False),
                name="department_code_unique_per_organization",
            ),
        ]

    def __str__(self) -> str:
        return self.name
