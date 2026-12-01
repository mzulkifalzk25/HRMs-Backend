from notifications.domain.rules import MUTABLE_TYPES, NOT_MUTABLE
from notifications.models import NotificationPreference
from shared.exceptions import DomainError


def set_muted(user, muted: list[str]) -> list[str]:
    if any(t not in MUTABLE_TYPES for t in muted):
        raise DomainError(NOT_MUTABLE, "type_not_mutable")
    clean = [t for t in MUTABLE_TYPES if t in set(muted)]
    NotificationPreference.objects.update_or_create(user=user, defaults={"muted": clean})
    return clean
