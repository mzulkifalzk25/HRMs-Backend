"""Read-only team access, scoped to one organization."""

from django.db.models import QuerySet

from shared.exceptions import DomainError, NotFoundError
from teams.domain.rules import TEAMS_INVALID
from teams.models import Team, TeamStatus


def org_teams(organization) -> QuerySet[Team]:
    return Team.objects.for_org(organization).prefetch_related("members")


def get_team(organization, team_id) -> Team:
    team = org_teams(organization).filter(pk=team_id).first()
    if team is None:
        raise NotFoundError("The requested team was not found.", "team_not_found")
    return team


def get_assignable_teams(organization, team_ids) -> list[Team]:
    """Guard: active teams of this organization."""
    wanted = {str(i) for i in team_ids}
    teams = list(Team.objects.for_org(organization).filter(pk__in=wanted, status=TeamStatus.ACTIVE))
    if len(teams) != len(wanted):
        raise DomainError(TEAMS_INVALID, "team_invalid")
    return teams


def name_in_use(organization, name: str, exclude_id=None) -> bool:
    found = Team.objects.for_org(organization).filter(name__iexact=name.strip())
    return found.exclude(pk=exclude_id).exists() if exclude_id else found.exists()
