"""Creating and changing teams. `member_ids` replaces the whole membership (contract E)."""

from departments.queries import get_assignable_department
from employees.queries import get_assignable_employees
from shared.exceptions import DomainError
from teams.domain.rules import LEAD_INVALID, MEMBERS_INVALID, NAME_TAKEN
from teams.models import Team
from teams.queries import name_in_use


def _resolve(organization, data: dict) -> dict:
    """Ids from the request → model objects (guards raise DomainError)."""
    resolved = dict(data)
    if "department_id" in data:
        resolved["department"] = get_assignable_department(
            organization, resolved.pop("department_id")
        )
    if "team_lead_id" in data:
        lead_id = resolved.pop("team_lead_id")
        resolved["team_lead"] = (
            get_assignable_employees(organization, [lead_id], LEAD_INVALID, "team_lead_invalid")[0]
            if lead_id
            else None
        )
    if "member_ids" in data:
        resolved["members"] = get_assignable_employees(
            organization, resolved.pop("member_ids"), MEMBERS_INVALID, "team_member_invalid"
        )
    if "name" in resolved:
        resolved["name"] = resolved["name"].strip()
    return resolved


def create_team(organization, data: dict) -> Team:
    fields = _resolve(organization, data)
    if name_in_use(organization, fields["name"]):
        raise DomainError(NAME_TAKEN, "team_name_taken")
    members = fields.pop("members", [])
    team = Team.objects.create(organization=organization, **fields)
    team.members.set(members)
    return team


def update_team(team: Team, changes: dict) -> Team:
    fields = _resolve(team.organization, changes)
    if "name" in fields and name_in_use(team.organization, fields["name"], exclude_id=team.pk):
        raise DomainError(NAME_TAKEN, "team_name_taken")
    if "members" in fields:
        team.members.set(fields.pop("members"))
    for field, value in fields.items():
        setattr(team, field, value)
    team.save(update_fields=[*fields, "updated_at"])
    return team
