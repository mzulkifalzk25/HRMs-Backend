"""Projects (contract E): everyone reads, HR writes; `PATCH {"status": "inactive"}` deactivates."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from projects.api.helpers.request_resolvers import get_project_or_response
from projects.api.serializers.project_read import ProjectReadSerializer
from projects.api.serializers.project_write import ProjectWriteSerializer
from projects.use_cases.projects import (
    CreateProjectUseCase,
    ListProjectsUseCase,
    UpdateProjectUseCase,
)
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class ProjectListCreateView(APIView):
    def get_permissions(self):
        return [IsAppUser()] if self.request.method == "GET" else [IsHRAdmin()]

    @extend_schema(responses=ProjectReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            projects = ListProjectsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(ProjectReadSerializer(projects, many=True).data, "Projects.")

    @extend_schema(request=ProjectWriteSerializer, responses=ProjectReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = ProjectWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            project = CreateProjectUseCase().execute(request.user, dict(serializer.validated_data))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            ProjectReadSerializer(project).data, "Project created.", status.HTTP_201_CREATED
        )


class ProjectDetailView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=ProjectWriteSerializer, responses=ProjectReadSerializer)
    def patch(self, request: Request, project_id) -> Response:
        project = get_project_or_response(request, project_id)
        if isinstance(project, Response):
            return project
        serializer = ProjectWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            project = UpdateProjectUseCase().execute(project, dict(serializer.validated_data))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(ProjectReadSerializer(project).data, "Project updated.")
