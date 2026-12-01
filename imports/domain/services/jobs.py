"""Upload, dry run and execution of import jobs (contract I)."""

from django.db import IntegrityError, transaction

from audit.domain.services.entries import record as audit
from audit.models import AuditAction, AuditEntity
from imports.domain.definitions import UPDATE_ALLOWED, label_of, mapping_problems
from imports.domain.services.planner import Planner
from imports.domain.workbook import read_workbook
from imports.models import ImportJob, ImportRow, ImportStatus, ImportType
from shared import clock
from shared.exceptions import ConflictError, DomainError
from shared.responses import USE_CASE_ERRORS

ALREADY_EXECUTED = "This import has already been run."


def upload(actor, *, import_type: str, file) -> ImportJob:
    data = file.read()
    columns, cells = read_workbook(file.name or "", data)
    file.seek(0)
    return ImportJob.objects.create(
        organization=actor.organization,
        type=import_type,
        file=file,
        file_name=file.name,
        file_size=len(data),
        created_by=actor,
        columns=columns,
        cells=cells,
        total_rows=len(cells),
    )


def _summary(rows: list[dict]) -> dict[str, int]:
    return {
        a: sum(1 for r in rows if r["action"] == a) for a in ("create", "update", "skip", "error")
    }


def _store_rows(job: ImportJob, rows: list[dict]) -> None:
    job.rows.all().delete()
    ImportRow.objects.bulk_create(
        ImportRow(
            job=job,
            row_number=r["row"],
            action=r["action"],
            key=str(r["key"])[:255],
            messages=r["messages"],
            changes=r["changes"],
        )
        for r in rows
    )


def _lock(job: ImportJob) -> ImportJob:
    return ImportJob.objects.select_for_update().get(pk=job.pk)


def dry_run(actor, job: ImportJob, *, mapping: dict, update_existing: bool):
    """Validates the mapping and plans every row; changes nothing but the job."""
    job = _lock(job)
    if job.status in (ImportStatus.COMPLETED, ImportStatus.FAILED):
        raise ConflictError(ALREADY_EXECUTED, "already_executed")
    clean = {k: (v or None) for k, v in mapping.items()}
    problems = mapping_problems(job.type, clean)
    if problems:
        key, message = next(iter(problems.items()))
        raise DomainError(f"{label_of(job.type, key)}: {message}", "mapping_invalid")
    unknown = [c for c in clean.values() if c and c not in job.columns]
    if unknown:
        raise DomainError(f"“{unknown[0]}” is not a column of this file.", "mapping_invalid")
    if update_existing and not UPDATE_ALLOWED[job.type]:
        raise DomainError(
            "Existing records cannot be updated by this import type.", "update_not_allowed"
        )
    job.mapping, job.update_existing = clean, update_existing
    with transaction.atomic():
        rows = [p.result for p in Planner(job, actor).plan()]
        transaction.set_rollback(True)  # planning may create first allocations: undo them
    _store_rows(job, rows)
    job.summary = _summary(rows)
    job.status = ImportStatus.VALIDATED
    job.save(update_fields=["mapping", "update_existing", "summary", "status", "updated_at"])
    return job, rows


def execute(actor, job: ImportJob):
    """Runs once: plans again against current data and applies each row in a savepoint."""
    job = _lock(job)
    if job.status in (ImportStatus.COMPLETED, ImportStatus.FAILED):
        raise ConflictError(ALREADY_EXECUTED, "already_executed")
    if job.status != ImportStatus.VALIDATED:
        raise ConflictError("Run a dry run before importing.", "dry_run_required")
    rows = []
    for planned in Planner(job, actor).plan():
        result = planned.result
        if planned.apply is not None:
            try:
                with transaction.atomic():
                    planned.apply()
            except IntegrityError:
                result = {**result, "action": "error", "messages": ["Could not be imported."]}
            except USE_CASE_ERRORS as exc:
                message = getattr(exc, "message", None) or str(exc) or "Could not be imported."
                result = {**result, "action": "error", "messages": [message]}
        rows.append(result)
    _store_rows(job, rows)
    summary = _summary(rows)
    job.summary = summary
    job.status = (
        ImportStatus.FAILED
        if summary["create"] + summary["update"] == 0 and summary["error"] > 0
        else ImportStatus.COMPLETED
    )
    job.executed_at = clock.now()
    job.save(update_fields=["summary", "status", "executed_at", "updated_at"])
    audit(
        actor,
        AuditAction.IMPORTED,
        AuditEntity.IMPORT,
        job.pk,
        f"{ImportType(job.type).label}: {job.file_name}",
        after={
            "Created": str(summary["create"]),
            "Updated": str(summary["update"]),
            "Skipped": str(summary["skip"]),
            "Errors": str(summary["error"]),
            "Update existing records": "Yes" if job.update_existing else "No",
        },
    )
    return job, rows
