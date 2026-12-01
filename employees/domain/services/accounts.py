"""Login accounts for people who exist as records only (for example after an HR sheet import).

Creating an account = sending the invitation link (D-043): the person sets their own password;
passwords are never chosen by HR, emailed or stored in plain text.
"""

from accounts.domain.rules import account_status, user_status
from accounts.domain.services.invitations import invite_user
from audit.domain.services.entries import record
from audit.models import AuditAction, AuditEntity
from employees.domain.services.history import employee_label
from employees.models import Employee


def create_accounts(actor, employees: list[Employee], *, resend: bool = False) -> dict:
    """Invites each person who has no account (and, with `resend`, those whose link is still
    unused). Deactivated people and people who already set a password are skipped."""
    invited, skipped = [], []
    for employee in employees:
        user = employee.user
        has_invitation = getattr(employee, "has_invitation", None)
        if has_invitation is None:
            has_invitation = user.invitation_tokens.exists()
        account = account_status(user, has_invitation)
        reason = None
        if user_status(user) == "inactive":
            reason = "This employee is inactive. Activate them first."
        elif account == "active":
            reason = "This employee already has an account."
        elif account == "invited" and not resend:
            reason = "An invitation was already sent. Choose resend to send a new link."
        if reason:
            skipped.append({"employee_id": str(employee.pk), "reason": reason})
            continue
        invite_user(user)
        record(
            actor,
            AuditAction.UPDATED,
            AuditEntity.EMPLOYEE,
            employee.pk,
            employee_label(employee),
            before={"Account": account},
            after={"Account": "invitation sent"},
        )
        invited.append(str(employee.pk))
    return {"invited": invited, "skipped": skipped}
