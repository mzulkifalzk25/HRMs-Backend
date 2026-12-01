"""Request ids → model objects for employee writes (guards raise DomainError)."""

from departments.queries import get_assignable_department
from employees.queries import get_assignable_designation, get_assignable_managers
from projects.queries import get_assignable_projects
from teams.queries import get_assignable_teams


def resolve_employee_fields(organization, data: dict) -> dict:
    fields = dict(data)
    if "department_id" in fields:
        fields["department"] = get_assignable_department(organization, fields.pop("department_id"))
    if "designation_id" in fields:
        fields["designation"] = get_assignable_designation(
            organization, fields.pop("designation_id")
        )
    if "manager_ids" in fields:
        fields["managers"] = get_assignable_managers(organization, fields.pop("manager_ids"))
    if "team_ids" in fields:
        fields["teams"] = get_assignable_teams(organization, fields.pop("team_ids"))
    if "project_ids" in fields:
        fields["projects"] = get_assignable_projects(organization, fields.pop("project_ids"))
    return fields
