"""`notify()`: the one way other apps create notifications (H.2).

Muted types are not created; a `dedupe_key` makes a notification "once only" per person (for
example one check-in reminder per day). Call inside the cause's transaction.
"""

from django.db import IntegrityError, transaction

from notifications.domain.rules import MUTABLE_TYPES
from notifications.models import Notification
from notifications.queries import muted_types


def notify(
    recipient,
    type: str,
    title: str,
    *,
    body: str | None = None,
    link: str | None = None,
    actor_name: str | None = None,
    source_type: str = "",
    source_id=None,
    dedupe_key: str | None = None,
) -> Notification | None:
    if type in MUTABLE_TYPES and type in muted_types(recipient):
        return None
    if (
        dedupe_key
        and Notification.objects.filter(recipient=recipient, dedupe_key=dedupe_key).exists()
    ):
        return None
    try:
        with transaction.atomic():
            return Notification.objects.create(
                organization=recipient.organization,
                recipient=recipient,
                type=type,
                title=title[:200],
                body=body or "",
                link=link or "",
                actor_name=actor_name or "",
                source_type=source_type,
                source_id=source_id,
                dedupe_key=dedupe_key,
            )
    except IntegrityError:  # a concurrent duplicate of a deduplicated notification
        return None
