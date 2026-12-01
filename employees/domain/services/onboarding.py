"""Every person has an employee record, including the first HR user created at onboarding."""

from django.utils import timezone

from accounts.queries import org_users
from employees.domain.services.employees import next_employee_code
from employees.models import Employee


def create_records_for_onboarded_users(sender, organization, **kwargs) -> None:
    """Receiver of `organization_created`: employee records for the organization's accounts
    that have none (the first HR user). Joining date = today in the organization's time zone;
    HR completes the designation later."""
    today = timezone.localtime(timezone=organization.zone).date()
    for user in org_users(organization).filter(employee__isnull=True):
        Employee.objects.create(
            user=user,
            organization=organization,
            employee_code=next_employee_code(organization),
            joining_date=today,
        )
