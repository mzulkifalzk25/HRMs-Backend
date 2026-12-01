from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

from shared.models import TenantModel
from shared.tenancy import TenantQuerySet


class DesignationStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    INACTIVE = "inactive", "Inactive"


class Designation(TenantModel):
    """A job title of the organization (contract E). Deactivated, never deleted."""

    title = models.CharField(max_length=80)
    status = models.CharField(
        max_length=10, choices=DesignationStatus.choices, default=DesignationStatus.ACTIVE
    )

    class Meta:
        ordering = ["title"]
        constraints = [
            models.UniqueConstraint(
                "organization", Lower("title"), name="designation_title_unique_per_organization"
            )
        ]

    def __str__(self) -> str:
        return self.title


class Employee(models.Model):
    """The HR record of a person. One-to-one with the user and shares its id (decision 7.3).

    Identity, role, department and status live on the user; this holds the employee fields.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        primary_key=True,
        on_delete=models.PROTECT,
        related_name="employee",
    )
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT)
    employee_code = models.CharField(max_length=20)
    phone = models.CharField(max_length=20, blank=True, default="")
    designation = models.ForeignKey(
        Designation, on_delete=models.PROTECT, null=True, blank=True, related_name="employees"
    )
    joining_date = models.DateField()
    managers = models.ManyToManyField(
        "self", symmetrical=False, blank=True, related_name="direct_reports"
    )
    deactivation_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        ordering = ["user__last_name", "user__first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "employee_code"],
                name="employee_code_unique_per_organization",
            )
        ]

    def __str__(self) -> str:
        return f"{self.employee_code} {self.user.full_name}"
