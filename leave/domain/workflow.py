"""Approval workflow engine (D-067, D-068, D-088, D-089). Pure port of `lib/workflow.ts`.

A request has ordered steps: `review` (recommend) or `decision` (approve/decline), `parallel` or
`sequential`, completion `any` or `all`. A `required` step blocks later steps until complete.

  parallel + any -> the first approval or decline completes the step
  parallel + all -> every assignee must approve; one decline declines
  sequential     -> assignees act in order; each must approve; one decline declines

HR may override any pending request with a reason. Requesters only cancel their own request.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from leave.domain.policy import CANCEL_APPROVED_UNTIL_DAY_BEFORE_START

ACTION_KINDS = (
    "approve",
    "decline",
    "recommend_approve",
    "recommend_decline",
    "comment",
    "override_approve",
    "override_decline",
    "cancel",
)
REASON_REQUIRED = frozenset({"decline", "override_approve", "override_decline", "comment"})
DECISIONS = frozenset({"approve", "decline"})
RECOMMENDATIONS = frozenset({"recommend_approve", "recommend_decline"})
OPEN_STATUSES = frozenset({"pending", "under_review", "pending_final_approval"})


@dataclass(frozen=True)
class Step:
    id: str
    kind: str  # review | decision
    mode: str  # parallel | sequential
    completion: str  # any | all
    required: bool
    assignee_ids: tuple[str, ...]

    @classmethod
    def from_dict(cls, data: dict) -> "Step":
        return cls(
            data["id"],
            data["kind"],
            data["mode"],
            data["completion"],
            bool(data["required"]),
            tuple(data["assignee_ids"]),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "mode": self.mode,
            "completion": self.completion,
            "required": self.required,
            "assignee_ids": list(self.assignee_ids),
        }


@dataclass(frozen=True)
class Action:
    actor_id: str
    kind: str
    step_id: str | None


@dataclass
class StepState:
    id: str
    status: str  # waiting | open | complete | skipped
    outcome: str | None
    pending_assignee_ids: list[str] = field(default_factory=list)


@dataclass
class WorkflowState:
    outcome: str  # pending | approved | declined | cancelled
    overridden: bool
    steps: list[StepState]


def _evaluate_step(step: Step, actions: Sequence[Action]) -> tuple[bool, str | None, list[str]]:
    relevant = DECISIONS if step.kind == "decision" else RECOMMENDATIONS
    first_by: dict[str, str] = {}
    for a in actions:
        if a.step_id != step.id or a.kind not in relevant or a.actor_id not in step.assignee_ids:
            continue
        first_by.setdefault(a.actor_id, a.kind)
    ordered = list(first_by.items())
    positive = "approve" if step.kind == "decision" else "recommend_approve"
    negative = "decline" if step.kind == "decision" else "recommend_decline"
    not_yet = [i for i in step.assignee_ids if i not in first_by]

    if step.kind == "review":
        if step.mode == "sequential":
            return not not_yet, None, not_yet[:1]
        done = bool(ordered) if step.completion == "any" else not not_yet
        return done, None, [] if done else not_yet

    if step.mode == "parallel" and step.completion == "any":
        if not ordered:
            return False, None, not_yet
        return True, "approved" if ordered[0][1] == positive else "declined", []
    if any(kind == negative for _, kind in ordered):
        return True, "declined", []
    if not not_yet:
        return True, "approved", []
    return False, None, not_yet[:1] if step.mode == "sequential" else not_yet


def evaluate(steps: Sequence[Step], actions: Sequence[Action]) -> WorkflowState:
    if any(a.kind == "cancel" for a in actions):
        return WorkflowState("cancelled", False, [StepState(s.id, "skipped", None) for s in steps])
    override = next(
        (a for a in actions if a.kind in ("override_approve", "override_decline")), None
    )
    states: list[StepState] = []
    blocked = declined = decisions_open = False
    for step in steps:
        if not step.assignee_ids:
            states.append(StepState(step.id, "skipped", None))
            continue
        complete, outcome, pending = _evaluate_step(step, actions)
        closed = override is not None or declined
        status = (
            "complete" if complete else "skipped" if closed else "waiting" if blocked else "open"
        )
        states.append(StepState(step.id, status, outcome, pending if status == "open" else []))
        if step.kind == "decision":
            if outcome == "declined":
                declined = True
            if not complete:
                decisions_open = True
        if step.required and not complete:
            blocked = True
    if override is not None:
        final = "approved" if override.kind == "override_approve" else "declined"
        return WorkflowState(final, True, states)
    has_decision = any(s.kind == "decision" and s.assignee_ids for s in steps)
    outcome = (
        "declined" if declined else "approved" if has_decision and not decisions_open else "pending"
    )
    return WorkflowState(outcome, False, states)


def derive_status(steps: Sequence[Step], actions: Sequence[Action]) -> str:
    state = evaluate(steps, actions)
    if state.outcome != "pending":
        return state.outcome
    if any(a.kind == "approve" for a in actions):
        return "pending_final_approval"
    if any(a.kind in RECOMMENDATIONS or a.kind == "comment" for a in actions):
        return "under_review"
    return "pending"


def allowed_actions(
    *,
    steps: Sequence[Step],
    actions: Sequence[Action],
    requester_id: str,
    start_date: date,
    today: date,
    viewer_id: str,
    viewer_role: str,
) -> list[str]:
    state = evaluate(steps, actions)
    is_requester = viewer_id == requester_id
    if state.outcome in ("cancelled", "declined"):
        return []
    if state.outcome == "approved":
        can_cancel = is_requester and CANCEL_APPROVED_UNTIL_DAY_BEFORE_START and today < start_date
        return ["cancel"] if can_cancel else []
    if is_requester:
        return ["cancel"]
    result: set[str] = set()
    participant = False
    for step, step_state in zip(steps, state.steps, strict=True):
        if viewer_id not in step.assignee_ids:
            continue
        participant = True
        if viewer_id not in step_state.pending_assignee_ids:
            continue
        if step.kind == "decision":
            result |= {"approve", "decline"}
        else:
            result |= {"recommend_approve", "recommend_decline"}
    is_decider = any(s.kind == "decision" and viewer_id in s.assignee_ids for s in steps)
    if viewer_role == "hr_admin" and not is_decider:
        result |= {"override_approve", "override_decline"}
    if participant or viewer_role == "hr_admin":
        result.add("comment")
    return [k for k in ACTION_KINDS if k in result]


def stage_for(allowed: Sequence[str]) -> str:
    if "approve" in allowed:
        return "final_approval"
    if "recommend_approve" in allowed:
        return "recommendation"
    return "review"


def step_id_for(steps: Sequence[Step], actor_id: str, kind: str) -> str | None:
    """The step an action belongs to (decisions and recommendations; others are request-level)."""
    step_kind = "decision" if kind in DECISIONS else "review" if kind in RECOMMENDATIONS else None
    if step_kind is None:
        return None
    return next((s.id for s in steps if s.kind == step_kind and actor_id in s.assignee_ids), None)
