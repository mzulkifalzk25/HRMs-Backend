"""Creating and changing projects. PM roles are checked here (contract E: 400 otherwise)."""

from accounts.models import Role
from employees.queries import get_assignable_employees
from projects.domain.rules import ASSOCIATE_PM_INVALID, CODE_TAKEN, SENIOR_PM_INVALID
from projects.models import Project
from projects.queries import code_in_use
from shared.exceptions import DomainError
from teams.queries import get_assignable_teams


def _pm(organization, employee_id, role: str, message: str, code: str):
    if not employee_id:
        return None
    employee = get_assignable_employees(organization, [employee_id], message, code)[0]
    if employee.user.role != role:
        raise DomainError(message, code)
    return employee


def _resolve(organization, data: dict) -> dict:
    resolved = dict(data)
    if "senior_pm_id" in data:
        resolved["senior_pm"] = _pm(
            organization,
            resolved.pop("senior_pm_id"),
            Role.SENIOR_PM,
            SENIOR_PM_INVALID,
            "senior_pm_invalid",
        )
    if "associate_pm_id" in data:
        resolved["associate_pm"] = _pm(
            organization,
            resolved.pop("associate_pm_id"),
            Role.ASSOCIATE_PM,
            ASSOCIATE_PM_INVALID,
            "associate_pm_invalid",
        )
    if "team_ids" in data:
        resolved["teams"] = get_assignable_teams(organization, resolved.pop("team_ids"))
    if "name" in resolved:
        resolved["name"] = resolved["name"].strip()
    if "code" in resolved:
        resolved["code"] = resolved["code"].strip().upper()
    return resolved


def create_project(organization, data: dict) -> Project:
    fields = _resolve(organization, data)
    if code_in_use(organization, fields["code"]):
        raise DomainError(CODE_TAKEN, "project_code_taken")
    teams = fields.pop("teams", [])
    project = Project.objects.create(organization=organization, **fields)
    project.teams.set(teams)
    return project


def update_project(project: Project, changes: dict) -> Project:
    fields = _resolve(project.organization, changes)
    if "code" in fields and code_in_use(project.organization, fields["code"], project.pk):
        raise DomainError(CODE_TAKEN, "project_code_taken")
    if "teams" in fields:
        project.teams.set(fields.pop("teams"))
    for field, value in fields.items():
        setattr(project, field, value)
    project.save(update_fields=[*fields, "updated_at"])
    return project
