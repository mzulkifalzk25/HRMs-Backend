"""Leave routing (D-064, D-066, D-089, provisional D-090). Pure port of `lib/routing.ts`.

  Employee / Team Lead with manager(s) -> the selected manager(s); any one decides (D-089)
  Employee / Team Lead without manager -> HR (D-066)
  Manager, Senior PM                   -> HR
  Associate PM                         -> Senior PM(s) of their projects; HR if none (D-090)
  HR Administrator                     -> another HR Administrator, never themselves

Optional reviewers (only when routed to managers): the Team Lead of the requester's active teams
and the Associate PM of their active projects. HR Administrators are always notified (D-064).
Nobody reviews or decides their own request (D-068).
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

NO_OTHER_HR = (
    "There is no other HR Administrator who can decide this request. "
    "Ask the system owner to add one."
)
CHOOSE_MANAGER = "Choose at least one manager."


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    role: str
    status: str
    manager_ids: tuple[str, ...] = ()
    team_ids: tuple[str, ...] = ()
    project_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class TeamInfo:
    id: str
    team_lead_id: str | None
    status: str


@dataclass(frozen=True)
class ProjectInfo:
    id: str
    senior_pm_id: str | None
    associate_pm_id: str | None
    status: str


@dataclass(frozen=True)
class OrgContext:
    people: Sequence[Person]
    teams: Sequence[TeamInfo] = ()
    projects: Sequence[ProjectInfo] = ()


@dataclass
class LeaveRoute:
    target: str
    decider_ids: list[str]
    mandatory_recipient_ids: list[str]
    manager_choices: list[dict[str, str]] = field(default_factory=list)
    reviewer_ids: list[str] = field(default_factory=list)
    problem: str | None = None


def _unique(ids) -> list[str]:
    return list(dict.fromkeys(ids))


def route_leave_request(
    requester_id: str, org: OrgContext, selected_manager_ids: Sequence[str] | None = None
) -> LeaveRoute:
    by_id = {p.id: p for p in org.people}

    def active(person_id: str | None) -> bool:
        return (
            bool(person_id)
            and person_id != requester_id
            and (by_id.get(person_id) is not None and by_id[person_id].status == "active")
        )

    hr_ids = [p.id for p in org.people if p.role == "hr_admin" and p.status == "active"]
    recipients = [i for i in hr_ids if i != requester_id]
    requester = by_id.get(requester_id)
    if requester is None:
        return LeaveRoute("hr", [], recipients, problem="Your employee record was not found.")

    def to_hr() -> LeaveRoute:
        deciders = [i for i in hr_ids if i != requester_id]
        return LeaveRoute("hr", deciders, recipients, problem=None if deciders else NO_OTHER_HR)

    if requester.role in ("hr_admin", "manager", "senior_pm"):
        return to_hr()
    if requester.role == "associate_pm":
        senior_pms = _unique(
            p.senior_pm_id
            for p in org.projects
            if p.status == "active" and p.associate_pm_id == requester_id and active(p.senior_pm_id)
        )
        return LeaveRoute("senior_pm", senior_pms, recipients) if senior_pms else to_hr()

    managers = [m for m in requester.manager_ids if active(m)]
    if not managers:
        return to_hr()
    choices = [{"id": m, "name": by_id[m].name} for m in managers]
    deciders = (
        [m for m in managers if m in selected_manager_ids]
        if selected_manager_ids is not None
        else managers
    )
    teams, projects = set(requester.team_ids), set(requester.project_ids)
    reviewers = _unique(
        [t.team_lead_id for t in org.teams if t.status == "active" and t.id in teams]
        + [p.associate_pm_id for p in org.projects if p.status == "active" and p.id in projects]
    )
    reviewers = [r for r in reviewers if active(r) and r not in deciders]
    return LeaveRoute(
        "managers",
        deciders,
        recipients,
        manager_choices=choices,
        reviewer_ids=reviewers,
        problem=None if deciders else CHOOSE_MANAGER,
    )
