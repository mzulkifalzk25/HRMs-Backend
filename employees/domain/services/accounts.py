"""Login accounts for people who exist as records only (for example after an HR sheet import).

Creating an account = emailing the login email and a random temporary password; the person must
choose their own password at first sign-in. HR never sees or chooses the password.
"""

from accounts.domain.rules import account_status, user_status
from accounts.domain.services.credentials import send_credentials
from audit.domain.services.entries import record
from audit.models import AuditAction, AuditEntity
from employees.domain.services.history import employee_label
from employees.models import Employee


def create_accounts(actor, employees: list[Employee], *, resend: bool = False) -> dict:
    """Emails credentials to each person who has no account (and, with `resend`, a new temporary
    password to those who have not signed in yet). Deactivated people and people who already
    chose their own password are skipped."""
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
            reason = "Credentials were already sent. Choose resend to send new ones."
        if reason:
            skipped.append({"employee_id": str(employee.pk), "reason": reason})
            continue
        send_credentials(user)
        record(
            actor,
            AuditAction.UPDATED,
            AuditEntity.EMPLOYEE,
            employee.pk,
            employee_label(employee),
            before={"Account": account},
            after={"Account": "credentials sent"},
        )
        invited.append(str(employee.pk))
    return {"invited": invited, "skipped": skipped}
