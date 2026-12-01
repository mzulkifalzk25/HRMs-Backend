from django.conf import settings
from django.db import models
from django.db.models import F, Q

from shared.models import TenantModel


class CheckInStatus(models.TextChoices):
    EARLY = "early", "Early"
    ON_TIME = "on_time", "On time"
    LATE = "late", "Late"


class CheckOutStatus(models.TextChoices):
    WITHIN_WINDOW = "within_window", "Within window"
    BEFORE_WINDOW = "before_window", "Before window"


class RecordSource(models.TextChoices):
    SELF = "self", "Check-in"
    IMPORT = "import", "Import"
    CORRECTION = "correction", "Correction"


class AttendanceRecord(TenantModel):
    """One session per person and day (F.2, Q-ATT-03). Statuses and durations are computed by the
    service on every write and stored for querying."""

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.PROTECT, related_name="attendance_records"
    )
    date = models.DateField()
    check_in_at = models.DateTimeField(null=True, blank=True)
    check_out_at = models.DateTimeField(null=True, blank=True)
    check_in_status = models.CharField(  # noqa: DJ001 (null while there is no check-in)
        max_length=10, choices=CheckInStatus.choices, null=True, blank=True
    )
    check_out_status = models.CharField(  # noqa: DJ001
        max_length=16, choices=CheckOutStatus.choices, null=True, blank=True
    )
    duration_ms = models.BigIntegerField(null=True, blank=True)
    overtime_ms = models.BigIntegerField(null=True, blank=True)
    corrected = models.BooleanField(default=False)
    source = models.CharField(max_length=12, choices=RecordSource.choices, default="self")

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "date"], name="attendance_one_record_per_day"
            ),
            models.CheckConstraint(
                condition=Q(check_out_at__isnull=True)
                | (Q(check_in_at__isnull=False) & Q(check_out_at__gt=F("check_in_at"))),
                name="attendance_check_out_after_check_in",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "date"]),
            models.Index(fields=["check_in_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.employee_id} {self.date}"


class AttendanceCorrection(TenantModel):
    """Append-only history of a record's corrections (F8)."""

    record = models.ForeignKey(
        AttendanceRecord, on_delete=models.CASCADE, related_name="corrections"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )
    actor_name = models.CharField(max_length=150)
    reason = models.TextField()
    before_check_in_at = models.DateTimeField(null=True, blank=True)
    before_check_out_at = models.DateTimeField(null=True, blank=True)
    after_check_in_at = models.DateTimeField(null=True, blank=True)
    after_check_out_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Correction of {self.record_id}"


class CorrectionRequestStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    DECLINED = "declined", "Declined"
    CANCELLED = "cancelled", "Cancelled"


class AttendanceCorrectionRequest(TenantModel):
    """An employee's request to correct their own day (F10-F14, provisional D-099)."""

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.PROTECT, related_name="correction_requests"
    )
    date = models.DateField()
    current_check_in_at = models.DateTimeField(null=True, blank=True)
    current_check_out_at = models.DateTimeField(null=True, blank=True)
    requested_check_in_at = models.DateTimeField()
    requested_check_out_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField()
    status = models.CharField(
        max_length=10,
        choices=CorrectionRequestStatus.choices,
        default=CorrectionRequestStatus.PENDING,
    )
    submitted_at = models.DateTimeField()
    deciders = models.ManyToManyField("employees.Employee", related_name="+")
    decided_by = models.ForeignKey(
        "employees.Employee", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-submitted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "date"],
                condition=Q(status="pending"),
                name="one_pending_correction_request_per_day",
            )
        ]

    def __str__(self) -> str:
        return f"Correction request {self.employee_id} {self.date}"
