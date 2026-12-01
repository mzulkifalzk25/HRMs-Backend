from django.db import transaction
from django.db.models import QuerySet

from notifications.domain.services.announcements import archive, publish
from notifications.models import Announcement
from notifications.queries import get_announcement, visible_announcements
from shared.tenancy import require_organization


class ListAnnouncementsUseCase:
    def execute(self, actor, *, include_inactive: bool = False) -> QuerySet[Announcement]:
        require_organization(actor)
        if include_inactive and actor.role != "hr_admin":
            raise PermissionError("You do not have permission to do this.")
        return visible_announcements(actor, include_inactive=include_inactive)


class PublishAnnouncementUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> Announcement:
        organization = require_organization(actor)
        return get_announcement(organization, publish(actor, **data).pk)


class ArchiveAnnouncementUseCase:
    @transaction.atomic
    def execute(self, actor, announcement_id) -> Announcement:
        organization = require_organization(actor)
        return archive(get_announcement(organization, announcement_id))
