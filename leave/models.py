from django.conf import settings
from django.db import models
from django.db.models import F, Q

from shared.models import BaseModel, TenantModel


class LeaveType(models.TextChoices):
    """D-060; the same values as `company_settings.domain.rules.LEAVE_TYPES`."""

    MEDICAL_SICK = "medical_sick", "Medical/Sick"
    CASUAL = "casual", "Casual"
    ANNUAL = "annual", "Annual"


class LeaveStatus(models.TextChoices):
    DRAFT = "draft", "Draft"  # in the contract enum; drafts are not implemented
    PENDING = "pending", "Pending"
    UNDER_REVIEW = "under_review", "Under review"
    PENDING_FINAL_APPROVAL = "pending_final_approval", "Pending final approval"
    APPROVED = "approved", "Approved"
    DECLINED = "declined", "Declined"
    CANCELLED = "cancelled", "Cancelled"


class RouteTarget(models.TextChoices):
    MANAGERS = "managers", "Managers"
    HR = "hr", "HR"
    SENIOR_PM = "senior_pm", "Senior PM"


class LeaveRequest(TenantModel):
    """A leave request. `steps` is the workflow built at submission (immutable afterwards);
    `status` is derived from steps + actions and stored for querying; `version` is the
    optimistic-concurrency token compared on every action."""

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.PROTECT, related_name="leave_requests"
    )
    leave_type = models.CharField(max_length=16, choices=LeaveType.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    requested_days = models.PositiveSmallIntegerField()
    reason = models.TextField()
    attachment = models.FileField(upload_to="leave-attachments/%Y/%m/", null=True, blank=True)
    attachment_name = models.CharField(max_length=255, blank=True, default="")
    attachment_size = models.PositiveIntegerField(null=True, blank=True)
    attachment_content_type = models.CharField(max_length=60, blank=True, default="")
    backdated = models.BooleanField(default=False)
    submitted_at = models.DateTimeField()
    routed_to = models.CharField(max_length=12, choices=RouteTarget.choices)
    steps = models.JSONField(default=list)
    status = models.CharField(
        max_length=24, choices=LeaveStatus.choices, default=LeaveStatus.PENDING
    )
    version = models.PositiveIntegerField(default=0)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")), name="leave_end_on_or_after_start"
            )
        ]
        indexes = [
            models.Index(fields=["employee", "start_date"]),
            models.Index(fields=["organization", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.employee_id} {self.leave_type} {self.start_date} to {self.end_date}"


class ParticipantKind(models.TextChoices):
    DECISION_MAKER = "decision_maker", "Decision-maker"
    REVIEWER = "reviewer", "Reviewer"
    RECIPIENT = "recipient", "Recipient"


class LeaveParticipant(BaseModel):
    request = models.ForeignKey(LeaveRequest, on_delete=models.CASCADE, related_name="participants")
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=16, choices=ParticipantKind.choices)
    mandatory = models.BooleanField(default=False)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["request", "employee", "kind"], name="leave_participant_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.kind} {self.employee_id}"


class ActionKind(models.TextChoices):
    APPROVE = "approve", "Approve"
    DECLINE = "decline", "Decline"
    RECOMMEND_APPROVE = "recommend_approve", "Recommend approval"
    RECOMMEND_DECLINE = "recommend_decline", "Recommend decline"
    COMMENT = "comment", "Comment"
    OVERRIDE_APPROVE = "override_approve", "HR override: approve"
    OVERRIDE_DECLINE = "override_decline", "HR override: decline"
    CANCEL = "cancel", "Cancel"


class ApprovalAction(BaseModel):
    """Append-only timeline of a request."""

    request = models.ForeignKey(LeaveRequest, on_delete=models.CASCADE, related_name="actions")
    step_id = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001
    actor = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=20, choices=ActionKind.choices)
    comment = models.TextField(blank=True, default="")
    at = models.DateTimeField()

    class Meta:
        ordering = ["at", "created_at"]
        indexes = [models.Index(fields=["request", "at"])]

    def __str__(self) -> str:
        return f"{self.kind} by {self.actor_id}"


class LedgerKind(models.TextChoices):
    ALLOCATION = "allocation", "Allocation"
    ADJUSTMENT = "adjustment", "Adjustment"
    DEDUCTION = "deduction", "Deduction"
    REVERSAL = "reversal", "Reversal"


class LeaveLedgerEntry(TenantModel):
    """Append-only ledger (D-062). allocated = allocations + adjustments; used = deductions minus
    reversals. At most one deduction and one reversal per request (database constraint)."""

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.PROTECT, related_name="leave_ledger"
    )
    leave_type = models.CharField(max_length=16, choices=LeaveType.choices)
    year = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=12, choices=LedgerKind.choices)
    days = models.SmallIntegerField()
    reason = models.TextField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    actor_name = models.CharField(max_length=150)
    at = models.DateTimeField()
    request = models.ForeignKey(
        LeaveRequest, on_delete=models.PROTECT, null=True, blank=True, related_name="ledger"
    )

    class Meta:
        ordering = ["at", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["request", "kind"],
                condition=Q(kind__in=["deduction", "reversal"]),
                name="leave_one_deduction_and_reversal_per_request",
            )
        ]
        indexes = [models.Index(fields=["employee", "year"])]

    def __str__(self) -> str:
        return f"{self.kind} {self.days} {self.leave_type} {self.year}"
