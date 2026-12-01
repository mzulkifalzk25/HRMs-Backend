from django.db import models
from django.db.models.functions import Lower

from shared.models import TenantModel


class TeamStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    INACTIVE = "inactive", "Inactive"


class Team(TenantModel):
    """A team of one department with an optional lead and many members (contract E)."""

    name = models.CharField(max_length=80)
    department = models.ForeignKey(
        "departments.Department", on_delete=models.PROTECT, related_name="teams"
    )
    team_lead = models.ForeignKey(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_teams",
    )
    members = models.ManyToManyField("employees.Employee", blank=True, related_name="teams")
    status = models.CharField(max_length=10, choices=TeamStatus.choices, default=TeamStatus.ACTIVE)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                "organization", Lower("name"), name="team_name_unique_per_organization"
            )
        ]
        indexes = [models.Index(fields=["department"])]

    def __str__(self) -> str:
        return self.name
