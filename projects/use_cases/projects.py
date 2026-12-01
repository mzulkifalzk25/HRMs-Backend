from django.db import transaction
from django.db.models import QuerySet

from projects.domain.services.projects import create_project, update_project
from projects.models import Project
from projects.queries import get_project, org_projects
from shared.tenancy import require_organization


class ListProjectsUseCase:
    def execute(self, actor) -> QuerySet[Project]:
        return org_projects(require_organization(actor))


class CreateProjectUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> Project:
        organization = require_organization(actor)
        return get_project(organization, create_project(organization, data).pk)


class UpdateProjectUseCase:
    @transaction.atomic
    def execute(self, project: Project, changes: dict) -> Project:
        update_project(project, changes)
        return get_project(project.organization, project.pk)
