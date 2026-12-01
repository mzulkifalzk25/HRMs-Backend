from django.conf import settings
from django.db import models

from shared.models import BaseModel, TenantModel


class ImportType(models.TextChoices):
    EMPLOYEES = "employees", "Employees"
    ATTENDANCE = "attendance", "Historical attendance"
    LEAVE_HISTORY = "leave_history", "Historical leave"
    LEAVE_BALANCES = "leave_balances", "Leave balances"


class ImportStatus(models.TextChoices):
    UPLOADED = "uploaded", "Uploaded"
    VALIDATED = "validated", "Validated"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"


class RowAction(models.TextChoices):
    CREATE = "create", "Create"
    UPDATE = "update", "Update"
    SKIP = "skip", "Skip"
    ERROR = "error", "Error"


class ImportJob(TenantModel):
    """An uploaded Excel file and its runs (contract I). Executed at most once (status checked
    under a row lock). `cells` keeps the parsed data rows as strings so dry runs and the execution
    read the same values."""

    type = models.CharField(max_length=16, choices=ImportType.choices)
    file = models.FileField(upload_to="imports/%Y/%m/")
    file_name = models.CharField(max_length=255)
    file_size = models.PositiveIntegerField()
    status = models.CharField(
        max_length=10, choices=ImportStatus.choices, default=ImportStatus.UPLOADED
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    columns = models.JSONField(default=list)
    cells = models.JSONField(default=list)
    total_rows = models.PositiveIntegerField(default=0)
    mapping = models.JSONField(null=True, blank=True)
    update_existing = models.BooleanField(default=False)
    summary = models.JSONField(null=True, blank=True)
    executed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.type} {self.file_name}"


class ImportRow(BaseModel):
    """A row result of the last dry run or the execution (replaced on each dry run)."""

    job = models.ForeignKey(ImportJob, on_delete=models.CASCADE, related_name="rows")
    row_number = models.PositiveIntegerField()
    action = models.CharField(max_length=8, choices=RowAction.choices)
    key = models.CharField(max_length=255)
    messages = models.JSONField(default=list)
    changes = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["row_number"]
        constraints = [
            models.UniqueConstraint(fields=["job", "row_number"], name="import_row_unique")
        ]

    def __str__(self) -> str:
        return f"Row {self.row_number}: {self.action}"
