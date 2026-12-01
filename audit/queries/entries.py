"""Read-only audit access, scoped to one organization."""

from django.db.models import QuerySet

from audit.models import AuditEntry


def org_entries(organization) -> QuerySet[AuditEntry]:
    return AuditEntry.objects.for_org(organization)


def org_actors(organization) -> list[dict[str, str]]:
    """People who appear as actors, sorted by name (the actor filter)."""
    rows = (
        org_entries(organization)
        .filter(actor__isnull=False)
        .values_list("actor_id", "actor_name")
        .distinct()
    )
    names: dict[str, str] = {}
    for actor_id, name in rows:
        names.setdefault(str(actor_id), name)
    return [{"id": i, "name": n} for i, n in sorted(names.items(), key=lambda kv: kv[1].lower())]
