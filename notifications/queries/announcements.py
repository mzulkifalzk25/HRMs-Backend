from django.db.models import Q, QuerySet

from accounts.models import User
from notifications.models import Announcement, AudienceKind
from shared import clock
from shared.exceptions import NotFoundError


def org_announcements(organization) -> QuerySet[Announcement]:
    return (
        Announcement.objects.for_org(organization)
        .select_related("author")
        .prefetch_related("departments", "teams")
    )


def get_announcement(organization, announcement_id) -> Announcement:
    found = org_announcements(organization).filter(pk=announcement_id).first()
    if found is None:
        raise NotFoundError("The requested announcement was not found.", "announcement_not_found")
    return found


def _active(queryset: QuerySet[Announcement], organization) -> QuerySet[Announcement]:
    today = clock.local_today(organization)
    return queryset.filter(archived=False).filter(
        Q(expires_on__isnull=True) | Q(expires_on__gte=today)
    )


def visible_announcements(user, *, include_inactive: bool = False) -> QuerySet[Announcement]:
    """Active announcements reaching the user (HR: every active one; with `include_inactive`,
    HR also gets archived and expired ones)."""
    organization = user.organization
    announcements = org_announcements(organization)
    if user.role == "hr_admin":
        return announcements if include_inactive else _active(announcements, organization)
    reaches = Q(audience_kind=AudienceKind.EVERYONE)
    if user.department_id:
        reaches |= Q(audience_kind=AudienceKind.DEPARTMENTS, departments=user.department_id)
    team_ids = (
        list(user.employee.teams.values_list("pk", flat=True)) if hasattr(user, "employee") else []
    )
    if team_ids:
        reaches |= Q(audience_kind=AudienceKind.TEAMS, teams__in=team_ids)
    return _active(announcements, organization).filter(reaches).distinct()


def audience_user_ids(announcement: Announcement) -> set:
    """Active people the announcement reaches (H.8)."""
    users = User.api_objects.for_org(announcement.organization).filter(
        is_active=True, deactivated_at__isnull=True
    )
    if announcement.audience_kind == AudienceKind.DEPARTMENTS:
        users = users.filter(department__in=announcement.departments.all())
    elif announcement.audience_kind == AudienceKind.TEAMS:
        users = users.filter(employee__teams__in=announcement.teams.all())
    return set(users.values_list("pk", flat=True).distinct())
