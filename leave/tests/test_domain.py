"""Ports of the frontend reference tests (routing, workflow, duration)."""

from datetime import date

from leave.domain.duration import leave_days, ranges_overlap
from leave.domain.recipients import leave_event_recipients
from leave.domain.routing import NO_OTHER_HR, OrgContext, Person, ProjectInfo, TeamInfo
from leave.domain.routing import route_leave_request as route
from leave.domain.workflow import Action, Step, allowed_actions, derive_status, evaluate


def person(pid, role="employee", status="active", managers=(), teams=(), projects=()):
    return Person(pid, pid.title(), role, status, tuple(managers), tuple(teams), tuple(projects))


ORG = OrgContext(
    people=[
        person("hr", "hr_admin"),
        person("hr2", "hr_admin"),
        person("mgr", "manager"),
        person("mgr2", "manager"),
        person("spm", "senior_pm"),
        person("apm", "associate_pm"),
        person("lead", "team_lead", managers=["mgr"], teams=["t1"]),
        person("ali", managers=["mgr", "mgr2"], teams=["t1"], projects=["p1"]),
        person("loner"),
    ],
    teams=[TeamInfo("t1", "lead", "active")],
    projects=[ProjectInfo("p1", "spm", "apm", "active")],
)


def test_routing_rules():
    r = route("ali", ORG)
    assert (r.target, r.decider_ids, r.reviewer_ids) == (
        "managers",
        ["mgr", "mgr2"],
        ["lead", "apm"],
    )
    assert r.mandatory_recipient_ids == ["hr", "hr2"]
    assert route("ali", ORG, ["mgr2"]).decider_ids == ["mgr2"]
    assert route("ali", ORG, []).problem == "Choose at least one manager."
    lead = route("lead", ORG)
    assert lead.decider_ids == ["mgr"] and "lead" not in lead.reviewer_ids
    assert route("apm", ORG).target == "senior_pm" and route("apm", ORG).decider_ids == ["spm"]
    assert route("loner", ORG).target == "hr"
    assert route("mgr", ORG).decider_ids == ["hr", "hr2"]
    hr = route("hr", ORG)
    assert hr.decider_ids == ["hr2"] and hr.mandatory_recipient_ids == ["hr2"]
    solo = OrgContext(people=[person("hr", "hr_admin")])
    assert route("hr", solo).problem == NO_OTHER_HR


def steps(review_required=False, rule="any", deciders=("m1", "m2"), reviewers=("r1",)):
    mode = "sequential" if rule == "sequential" else "parallel"
    completion = "any" if rule == "any" else "all"
    return [
        Step("review", "review", "parallel", "all", review_required, tuple(reviewers)),
        Step("decision", "decision", mode, completion, True, tuple(deciders)),
    ]


def act(actor, kind, step=None):
    step = step or ("decision" if kind in ("approve", "decline") else "review")
    return Action(actor, kind, step if kind not in ("comment", "cancel") or step else None)


def test_workflow_rules():
    assert derive_status(steps(), [act("m1", "approve")]) == "approved"
    assert derive_status(steps(rule="all"), [act("m1", "approve")]) == "pending_final_approval"
    assert derive_status(steps(rule="all"), [act("m1", "approve"), act("m2", "decline")]) == (
        "declined"
    )
    assert derive_status(steps(), [act("r1", "recommend_decline")]) == "under_review"
    assert evaluate(steps(), [act("x", "approve")]).outcome == "pending"  # not assigned
    seq = evaluate(steps(rule="sequential"), [])
    assert seq.steps[1].pending_assignee_ids == ["m1"]
    blocked = evaluate(steps(review_required=True), [])
    assert blocked.steps[1].status == "waiting"
    assert evaluate(steps(), [Action("hr", "override_decline", None)]).outcome == "declined"
    assert derive_status(steps(), [Action("ali", "cancel", None)]) == "cancelled"
    assert evaluate([Step("decision", "decision", "parallel", "any", True, ())], []).outcome == (
        "pending"
    )


def test_allowed_actions():
    common = {"requester_id": "ali", "start_date": date(2026, 12, 14), "today": date(2026, 11, 25)}
    s = steps()
    assert allowed_actions(
        steps=s, actions=[], viewer_id="m1", viewer_role="manager", **common
    ) == [
        "approve",
        "decline",
        "comment",
    ]
    assert allowed_actions(
        steps=s, actions=[], viewer_id="r1", viewer_role="team_lead", **common
    ) == ["recommend_approve", "recommend_decline", "comment"]
    assert allowed_actions(
        steps=s, actions=[], viewer_id="ali", viewer_role="employee", **common
    ) == ["cancel"]
    assert allowed_actions(
        steps=s, actions=[], viewer_id="hr", viewer_role="hr_admin", **common
    ) == [
        "comment",
        "override_approve",
        "override_decline",
    ]
    assert (
        allowed_actions(steps=s, actions=[], viewer_id="x", viewer_role="manager", **common) == []
    )
    approved = [act("m1", "approve")]
    assert allowed_actions(
        steps=s, actions=approved, viewer_id="ali", viewer_role="employee", **common
    ) == ["cancel"]
    started = {**common, "today": date(2026, 12, 14)}
    assert (
        allowed_actions(
            steps=s, actions=approved, viewer_id="ali", viewer_role="employee", **started
        )
        == []
    )
    declined = [act("m1", "decline")]
    assert (
        allowed_actions(steps=s, actions=declined, viewer_id="m2", viewer_role="manager", **common)
        == []
    )


def test_duration_and_overlap():
    assert leave_days(date(2026, 12, 14), date(2026, 12, 15)) == 2
    assert leave_days(date(2026, 12, 12), date(2026, 12, 13)) == 0  # weekend
    assert leave_days(date(2026, 12, 24), date(2026, 12, 28), {date(2026, 12, 25)}) == 2
    assert ranges_overlap(date(2026, 1, 1), date(2026, 1, 3), date(2026, 1, 3), date(2026, 1, 5))
    assert not ranges_overlap(
        date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 5)
    )


def test_recipients_never_include_the_actor_and_dedupe():
    got = leave_event_recipients(
        "submitted",
        requester_id="ali",
        decider_ids=["mgr", "hr"],
        reviewer_ids=["lead"],
        hr_ids=["hr", "hr2"],
        actor_id="ali",
    )
    assert [(r.employee_id, r.type, r.role) for r in got] == [
        ("mgr", "approval_required", "decide"),
        ("hr", "approval_required", "decide"),
        ("lead", "approval_required", "review"),
        ("hr2", "leave_submitted", None),
    ]
    cancelled = leave_event_recipients(
        "cancelled",
        requester_id="ali",
        decider_ids=["mgr"],
        reviewer_ids=[],
        hr_ids=["hr"],
        actor_id="ali",
        was_pending=False,
    )
    assert [r.employee_id for r in cancelled] == ["hr"]
