"""`record()`: the only way to write the audit log. Call it inside the change's transaction."""

from audit.models import AuditEntry
from shared import clock

MAX_LABEL = 200


def record(
    actor,
    action: str,
    entity: str,
    entity_id,
    entity_label: str,
    *,
    before: dict | None = None,
    after: dict | None = None,
    reason: str | None = None,
    organization=None,
) -> AuditEntry:
    """`before`/`after` are display strings of the changed fields only ({label: value}).

    `actor` is the signed-in user (None = the system, e.g. a scheduled job); the organization
    comes from the actor unless given.
    """
    return AuditEntry.objects.create(
        organization=organization or actor.organization,
        at=clock.now(),
        actor=actor,
        actor_name=actor.full_name if actor else "System",
        action=action,
        entity=entity,
        entity_id=entity_id,
        entity_label=entity_label[:MAX_LABEL],
        reason=(reason or "").strip() or None,
        before=before or None,
        after=after or None,
    )
