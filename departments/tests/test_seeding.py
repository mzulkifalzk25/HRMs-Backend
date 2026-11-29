"""Onboarding a new organization seeds its default departments (through the signal)."""

import pytest

from departments.domain.rules import DEFAULT_DEPARTMENTS
from departments.models import Department
from organizations.use_cases.onboarding.create import CreateOrganizationUseCase

pytestmark = pytest.mark.django_db


def test_new_organization_gets_the_default_departments():
    result = CreateOrganizationUseCase().execute(
        name="Formbax Demo",
        contact_email="contact@formbax.test",
        timezone="Asia/Karachi",
        hr_email="sana.demo@formbax.test",
        hr_first_name="Sana",
        hr_last_name="Demo",
    )
    departments = Department.objects.for_org(result.organization)
    assert sorted(departments.values_list("name", flat=True)) == sorted(DEFAULT_DEPARTMENTS)
    assert set(departments.values_list("status", flat=True)) == {"active"}
