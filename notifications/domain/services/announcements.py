"""Publishing and archiving announcements; publishing notifies the audience (except the author)."""

from accounts.models import User
from departments.models import Department, DepartmentStatus
from notifications.domain.rules import (
    AUDIENCE_EMPTY,
    AUDIENCE_INVALID,
    EXPIRY_PAST,
    announcement_link,
)
from notifications.domain.services.notify import notify
from notifications.models import Announcement, AudienceKind, NotificationType
from notifications.queries import audience_user_ids
from shared import clock
from shared.exceptions import DomainError
from teams.models import Team, TeamStatus


def publish(author, *, title: str, body: str, audience: dict, expires_on=None) -> Announcement:
    organization = author.organization
    kind, ids = audience["kind"], {str(i) for i in audience.get("ids", [])}
    if expires_on is not None and expires_on < clock.local_today(organization):
        raise DomainError(EXPIRY_PAST, "expiry_in_past")
    targets = []
    if kind != AudienceKind.EVERYONE:
        if not ids:
            raise DomainError(AUDIENCE_EMPTY, "audience_invalid")
        model, active = (
            (Department, DepartmentStatus.ACTIVE)
            if kind == AudienceKind.DEPARTMENTS
            else (Team, TeamStatus.ACTIVE)
        )
        targets = list(model.objects.for_org(organization).filter(pk__in=ids, status=active))
        if len(targets) != len(ids):
            raise DomainError(AUDIENCE_INVALID, "audience_invalid")
    announcement = Announcement.objects.create(
        organization=organization,
        title=title.strip(),
        body=body.strip(),
        audience_kind=kind,
        author=author,
        expires_on=expires_on,
    )
    if kind == AudienceKind.DEPARTMENTS:
        announcement.departments.set(targets)
    elif kind == AudienceKind.TEAMS:
        announcement.teams.set(targets)
    recipients = audience_user_ids(announcement) - {author.pk}
    for user in User.api_objects.filter(pk__in=recipients):
        notify(
            user,
            NotificationType.ANNOUNCEMENT,
            announcement.title,
            body=announcement.body[:300],
            link=announcement_link(announcement.pk),
            actor_name=author.full_name,
            source_type="announcement",
            source_id=announcement.pk,
        )
    return announcement


def archive(announcement: Announcement) -> Announcement:
    if not announcement.archived:
        announcement.archived = True
        announcement.save(update_fields=["archived", "updated_at"])
    return announcement
