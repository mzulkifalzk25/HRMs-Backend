from django.db import transaction

from reports.domain.services import reports as service
from shared.tenancy import require_organization


def _filters(data: dict) -> service.Filters:
    return service.Filters(
        start=data["from_"],
        end=data["to"],
        department=str(data["department"]) if data.get("department") else None,
        team=str(data["team"]) if data.get("team") else None,
        employee=str(data["employee"]) if data.get("employee") else None,
    )


class ReportUseCase:
    builders = {
        "attendance": service.attendance_report,
        "leave": service.leave_report,
        "employees": service.employees_report,
        "departments": service.departments_report,
    }

    @transaction.atomic  # the leave report creates first allocations (row locks)
    def execute(self, actor, report: str, query: dict):
        require_organization(actor)
        return self.builders[report](actor, _filters(query))
