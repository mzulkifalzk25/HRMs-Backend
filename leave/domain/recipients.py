"""Who is notified about a leave event and with which words (D-064, D-089).
Port of `leave-recipients.ts` and `leave-messages.ts`.

  submitted         -> decision-makers and reviewers `approval_required`; HR `leave_submitted`
  approved/declined -> requester and HR
  cancelled         -> HR, plus decision-makers and reviewers while it was still pending

The actor is never notified of their own action; one notification per person (first wins).
"""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Recipient:
    employee_id: str
    type: str
    role: str | None = None  # decide | review (approval_required only)


def leave_event_recipients(
    event: str,
    *,
    requester_id: str,
    decider_ids: Sequence[str],
    reviewer_ids: Sequence[str],
    hr_ids: Sequence[str],
    actor_id: str,
    was_pending: bool = False,
) -> list[Recipient]:
    result: dict[str, Recipient] = {}

    def add(employee_id: str, type_: str, role: str | None = None) -> None:
        if employee_id == actor_id or employee_id in result:
            return
        result[employee_id] = Recipient(employee_id, type_, role)

    if event == "submitted":
        for i in decider_ids:
            add(i, "approval_required", "decide")
        for i in reviewer_ids:
            add(i, "approval_required", "review")
        for i in hr_ids:
            add(i, "leave_submitted")
    elif event in ("approved", "declined"):
        type_ = "leave_approved" if event == "approved" else "leave_declined"
        add(requester_id, type_)
        for i in hr_ids:
            add(i, type_)
    elif event == "cancelled":
        for i in hr_ids:
            add(i, "leave_cancelled")
        if was_pending:
            for i in [*decider_ids, *reviewer_ids]:
                add(i, "leave_cancelled")
    return list(result.values())


def leave_message(
    recipient: Recipient,
    *,
    employee_name: str,
    leave_type_label: str,
    period: str,
    for_requester: bool,
    comment: str | None = None,
) -> tuple[str, str]:
    whose = "Your" if for_requester else f"{employee_name}’s"
    leave = f"{leave_type_label} leave"

    def with_comment(text: str) -> str:
        return f"{text} “{comment}”" if comment else text

    if recipient.type == "approval_required":
        if recipient.role == "review":
            return (
                f"Review requested: {employee_name}’s {leave}",
                f"{period}. You can comment or recommend; the manager decides.",
            )
        return f"Decision needed: {employee_name}’s {leave}", f"{period}."
    if recipient.type == "leave_submitted":
        return f"{employee_name} requested {leave}", f"{period}."
    if recipient.type == "leave_approved":
        return f"{whose} {leave} was approved", with_comment(f"{period}.")
    if recipient.type == "leave_declined":
        return f"{whose} {leave} was declined", with_comment(f"{period}.")
    if recipient.type == "leave_cancelled":
        return f"{employee_name} cancelled {leave}", f"{period}."
    return f"{employee_name}: {leave}", f"{period}."
