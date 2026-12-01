from django.db import transaction

from imports.domain.services.employee_records import RecordImport
from shared.tenancy import require_organization


class ImportEmployeeRecordsUseCase:
    @transaction.atomic
    def execute(self, actor, *, file, dry_run: bool, department_id=None) -> dict:
        require_organization(actor)
        data = file.read()
        job = RecordImport(
            actor, file_name=file.name or "", data=data, default_department_id=department_id
        )
        result = job.run(dry_run=dry_run)
        if dry_run:
            transaction.set_rollback(True)
        return result
