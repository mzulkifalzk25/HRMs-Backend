from django.db.models import QuerySet

from audit.models import AuditEntry
from audit.queries import org_actors, org_entries
from shared.tenancy import require_organization


class ListAuditEntriesUseCase:
    def execute(self, actor) -> QuerySet[AuditEntry]:
        return org_entries(require_organization(actor))


class ListAuditActorsUseCase:
    def execute(self, actor) -> list[dict[str, str]]:
        return org_actors(require_organization(actor))
