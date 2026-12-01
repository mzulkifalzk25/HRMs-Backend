"""Run every few minutes from cron (A.6): `python manage.py send_attendance_reminders`.
Idempotent: each reminder is created at most once."""

from django.core.management.base import BaseCommand

from attendance.domain.services.reminders import send_reminders
from organizations.models import Organization, OrganizationStatus


class Command(BaseCommand):
    help = "Create due attendance reminders for every active organization."

    def handle(self, *args, **options) -> None:
        total = 0
        for organization in Organization.objects.filter(status=OrganizationStatus.ACTIVE):
            total += send_reminders(organization)
        self.stdout.write(f"Created {total} reminder(s).")
