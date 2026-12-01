"""Read-only project access, scoped to one organization."""

from django.db.models import QuerySet

from projects.domain.rules import PROJECTS_INVALID
from projects.models import Project, ProjectStatus
from shared.exceptions import DomainError, NotFoundError


def org_projects(organization) -> QuerySet[Project]:
    return Project.objects.for_org(organization).prefetch_related("teams")


def get_project(organization, project_id) -> Project:
    project = org_projects(organization).filter(pk=project_id).first()
    if project is None:
        raise NotFoundError("The requested project was not found.", "project_not_found")
    return project


def get_assignable_projects(organization, project_ids) -> list[Project]:
    """Guard: active projects of this organization."""
    wanted = {str(i) for i in project_ids}
    projects = list(
        Project.objects.for_org(organization).filter(pk__in=wanted, status=ProjectStatus.ACTIVE)
    )
    if len(projects) != len(wanted):
        raise DomainError(PROJECTS_INVALID, "project_invalid")
    return projects


def code_in_use(organization, code: str, exclude_id=None) -> bool:
    found = Project.objects.for_org(organization).filter(code=code)
    return found.exclude(pk=exclude_id).exists() if exclude_id else found.exists()
