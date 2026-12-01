from django.db import transaction

from imports.domain.services import jobs as service
from imports.models import ImportJob
from imports.queries import get_job, org_jobs
from shared.tenancy import require_organization


class UploadUseCase:
    @transaction.atomic
    def execute(self, actor, *, import_type: str, file) -> ImportJob:
        require_organization(actor)
        return service.upload(actor, import_type=import_type, file=file)


class ListJobsUseCase:
    def execute(self, actor):
        return org_jobs(require_organization(actor)).order_by("-created_at", "-pk")


class GetJobUseCase:
    def execute(self, actor, job_id) -> ImportJob:
        return get_job(require_organization(actor), job_id)


class DryRunUseCase:
    @transaction.atomic
    def execute(self, actor, job_id, *, mapping: dict, update_existing: bool):
        job = get_job(require_organization(actor), job_id)
        return service.dry_run(actor, job, mapping=mapping, update_existing=update_existing)


class ExecuteUseCase:
    @transaction.atomic
    def execute(self, actor, job_id):
        return service.execute(actor, get_job(require_organization(actor), job_id))
