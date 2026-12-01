from django.db import transaction
from django.db.models import QuerySet

from notifications.domain.services.preferences import set_muted
from notifications.models import Notification
from notifications.queries import get_own_notification, muted_types, own_notifications
from shared.tenancy import require_organization


class ListNotificationsUseCase:
    def execute(self, actor) -> QuerySet[Notification]:
        require_organization(actor)
        return own_notifications(actor)


class UnreadCountUseCase:
    def execute(self, actor) -> int:
        return own_notifications(actor).filter(read=False).count()


class MarkReadUseCase:
    @transaction.atomic
    def execute(self, actor, notification_id) -> Notification:
        notification = get_own_notification(actor, notification_id)
        if not notification.read:
            notification.read = True
            notification.save(update_fields=["read", "updated_at"])
        return notification


class MarkAllReadUseCase:
    @transaction.atomic
    def execute(self, actor) -> int:
        return own_notifications(actor).filter(read=False).update(read=True)


class GetPreferencesUseCase:
    def execute(self, actor) -> list[str]:
        return muted_types(actor)


class UpdatePreferencesUseCase:
    @transaction.atomic
    def execute(self, actor, muted: list[str]) -> list[str]:
        return set_muted(actor, muted)
