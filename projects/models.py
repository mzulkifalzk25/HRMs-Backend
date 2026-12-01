from django.db import models

from shared.models import TenantModel


class ProjectStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    INACTIVE = "inactive", "Inactive"


class Project(TenantModel):
    """A project with an optional Senior PM and Associate PM, staffed by teams and people."""

    name = models.CharField(max_length=120)
    code = models.CharField(max_length=12)
    senior_pm = models.ForeignKey(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="senior_pm_projects",
    )
    associate_pm = models.ForeignKey(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="associate_pm_projects",
    )
    teams = models.ManyToManyField("teams.Team", blank=True, related_name="projects")
    members = models.ManyToManyField("employees.Employee", blank=True, related_name="projects")
    status = models.CharField(
        max_length=10, choices=ProjectStatus.choices, default=ProjectStatus.ACTIVE
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="project_code_unique_per_organization"
            )
        ]

    def __str__(self) -> str:
        return f"{self.code} {self.name}"
