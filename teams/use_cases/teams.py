from django.db import transaction
from django.db.models import QuerySet

from shared.tenancy import require_organization
from teams.domain.services.teams import create_team, update_team
from teams.models import Team
from teams.queries import get_team, org_teams


class ListTeamsUseCase:
    def execute(self, actor) -> QuerySet[Team]:
        return org_teams(require_organization(actor))


class CreateTeamUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> Team:
        organization = require_organization(actor)
        return get_team(organization, create_team(organization, data).pk)


class UpdateTeamUseCase:
    @transaction.atomic
    def execute(self, team: Team, changes: dict) -> Team:
        update_team(team, changes)
        return get_team(team.organization, team.pk)
