"""The six application roles (D-040). The Django superuser is separate and has no role (D-041)."""

from django.db import models


class Role(models.TextChoices):
    HR_ADMIN = "hr_admin", "HR Administrator"
    MANAGER = "manager", "Manager"
    SENIOR_PM = "senior_pm", "Senior Project Manager"
    ASSOCIATE_PM = "associate_pm", "Associate Project Manager"
    TEAM_LEAD = "team_lead", "Team Lead"
    EMPLOYEE = "employee", "Employee"


ALL_ROLES: tuple[str, ...] = tuple(Role.values)
# Roles that see a reporting scope (directory, team views, approvals).
MANAGER_ROLES: tuple[str, ...] = (
    Role.MANAGER,
    Role.SENIOR_PM,
    Role.ASSOCIATE_PM,
    Role.TEAM_LEAD,
)
