"""The organization data routing needs, as plain values (`domain.routing.OrgContext`)."""

from accounts.domain.rules import user_status
from employees.models import Employee
from leave.domain.routing import OrgContext, Person, ProjectInfo, TeamInfo
from projects.models import Project
from teams.models import Team


def org_context(organization) -> OrgContext:
    people = [
        Person(
            id=str(e.pk),
            name=e.user.full_name,
            role=e.user.role,
            status=user_status(e.user),
            manager_ids=tuple(str(m.pk) for m in e.managers.all()),
            team_ids=tuple(str(t.pk) for t in e.teams.all()),
            project_ids=tuple(str(p.pk) for p in e.projects.all()),
        )
        for e in Employee.objects.for_org(organization)
        .filter(user__is_deleted=False)
        .select_related("user")
        .prefetch_related("managers", "teams", "projects")
    ]
    teams = [
        TeamInfo(str(t.pk), str(t.team_lead_id) if t.team_lead_id else None, t.status)
        for t in Team.objects.for_org(organization)
    ]
    projects = [
        ProjectInfo(
            str(p.pk),
            str(p.senior_pm_id) if p.senior_pm_id else None,
            str(p.associate_pm_id) if p.associate_pm_id else None,
            p.status,
        )
        for p in Project.objects.for_org(organization)
    ]
    return OrgContext(people, teams, projects)
