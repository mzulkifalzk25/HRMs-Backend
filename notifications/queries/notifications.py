from django.db.models import QuerySet

from notifications.models import Notification, NotificationPreference
from shared.exceptions import NotFoundError


def own_notifications(user) -> QuerySet[Notification]:
    return Notification.objects.filter(recipient=user)


def get_own_notification(user, notification_id) -> Notification:
    """Someone else's notification looks missing (404)."""
    found = own_notifications(user).filter(pk=notification_id).first()
    if found is None:
        raise NotFoundError("The requested notification was not found.", "notification_not_found")
    return found


def muted_types(user) -> list[str]:
    preference = NotificationPreference.objects.filter(user=user).first()
    return list(preference.muted) if preference else []
