import pytest

from employees.domain.services.scope import visible_employee_ids
from employees.tests.helpers import make_employee
from projects.models import Project
from teams.models import Team

pytestmark = pytest.mark.django_db


def ids(*employees):
    return {str(e.pk) for e in employees}


def test_scope_per_role():
    hr = make_employee(role="hr_admin")
    org = hr.organization
    manager = make_employee(org, role="manager")
    lead = make_employee(org, role="team_lead", managers=[manager])
    worker = make_employee(org, managers=[lead])  # indirect report of the manager
    outsider = make_employee(org)
    spm = make_employee(org, role="senior_pm")
    apm = make_employee(org, role="associate_pm")
    project_member = make_employee(org)

    team = Team.objects.create(
        organization=org, name="Frontend", department=worker.user.department, team_lead=lead
    )
    team.members.set([worker, outsider])
    project = Project.objects.create(
        organization=org, name="Portal", code="PRT", senior_pm=spm, associate_pm=apm
    )
    project.teams.set([team])
    project.members.set([project_member])

    assert visible_employee_ids(hr.user) is None
    assert visible_employee_ids(worker.user) == set()
    assert visible_employee_ids(manager.user) == ids(lead, worker)
    assert visible_employee_ids(lead.user) == ids(worker, outsider)
    assert visible_employee_ids(spm.user) == ids(worker, outsider, project_member)
    assert visible_employee_ids(apm.user) == ids(worker, outsider, project_member)
