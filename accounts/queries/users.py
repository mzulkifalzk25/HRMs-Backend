"""Read-only user lookups. Always through `User.api_objects` (soft-deleted accounts excluded)."""

from accounts.models import User


def find_user_by_email(email: str) -> User | None:
    """Global lookup by login email (emails are unique across organizations)."""
    return (
        User.api_objects.select_related("organization").filter(email__iexact=email.strip()).first()
    )


def find_user_by_id(user_id) -> User | None:
    """Global lookup for session tokens; tenant reads use `org_users` instead."""
    return User.api_objects.select_related("organization").filter(pk=user_id).first()


def email_in_use(email: str, exclude_user_id=None) -> bool:
    users = User.api_objects.filter(email__iexact=email.strip())
    if exclude_user_id is not None:
        users = users.exclude(pk=exclude_user_id)
    return users.exists()


def employee_summary(user: User) -> dict[str, str | None]:
    """Employee fields shown on the session user (C.2).

    The employee record arrives with the employees module (one-to-one `user.employee`);
    until then, and for accounts without one, the fields are null.
    """
    employee = getattr(user, "employee", None)
    if employee is None:
        return {"employee_code": None, "designation": None, "department": None}
    designation = getattr(employee, "designation", None)
    department = getattr(employee, "department", None)
    return {
        "employee_code": getattr(employee, "employee_code", None),
        "designation": getattr(designation, "title", None),
        "department": getattr(department, "name", None),
    }
