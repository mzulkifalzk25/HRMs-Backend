from django.db.models import QuerySet

from imports.models import ImportJob
from shared.exceptions import NotFoundError


def org_jobs(organization) -> QuerySet[ImportJob]:
    return ImportJob.objects.for_org(organization).select_related("created_by")


def get_job(organization, job_id) -> ImportJob:
    job = org_jobs(organization).filter(pk=job_id).first()
    if job is None:
        raise NotFoundError("The requested import was not found.", "import_not_found")
    return job
