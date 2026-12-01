from django.conf import settings
from django.db import models

from company_settings.domain.rules import DEFAULT_ALLOCATION
from shared.models import BaseModel, TenantModel


class DecisionRule(models.TextChoices):
    """How several decision-makers decide (D-067): any one, all, or in order."""

    ANY = "any", "Any one decides"
    ALL = "all", "All must approve"
    SEQUENTIAL = "sequential", "In order"


def default_allocation() -> dict[str, int]:
    return dict(DEFAULT_ALLOCATION)


class CompanySettings(BaseModel):
    """One row per organization, created on first read. Policy values that are not editable yet
    (attendance times, working days) live in code (Q-SET-01)."""

    organization = models.OneToOneField(
        "organizations.Organization", on_delete=models.PROTECT, related_name="company_settings"
    )
    company_name = models.CharField(max_length=120)
    legal_name = models.CharField(max_length=160, blank=True, default="")
    contact_email = models.CharField(max_length=254, blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    address = models.CharField(max_length=300, blank=True, default="")
    default_allocation = models.JSONField(default=default_allocation)
    decision_rule = models.CharField(
        max_length=12, choices=DecisionRule.choices, default=DecisionRule.ANY
    )
    review_required = models.BooleanField(default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name_plural = "company settings"

    def __str__(self) -> str:
        return f"Settings of {self.organization}"


class Holiday(TenantModel):
    """A company-wide holiday (Q-SET-02): leave durations skip it."""

    date = models.DateField()
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "date"], name="holiday_date_unique_per_organization"
            )
        ]

    def __str__(self) -> str:
        return f"{self.date} {self.name}"
