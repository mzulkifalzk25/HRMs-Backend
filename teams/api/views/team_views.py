"""Teams (contract E): everyone reads, HR writes; `PATCH {"status": "inactive"}` deactivates."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response
from teams.api.helpers.request_resolvers import get_team_or_response
from teams.api.serializers.team_read import TeamReadSerializer
from teams.api.serializers.team_write import TeamWriteSerializer
from teams.use_cases.teams import CreateTeamUseCase, ListTeamsUseCase, UpdateTeamUseCase


class TeamListCreateView(APIView):
    def get_permissions(self):
        return [IsAppUser()] if self.request.method == "GET" else [IsHRAdmin()]

    @extend_schema(responses=TeamReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            teams = ListTeamsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(TeamReadSerializer(teams, many=True).data, "Teams.")

    @extend_schema(request=TeamWriteSerializer, responses=TeamReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = TeamWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            team = CreateTeamUseCase().execute(request.user, dict(serializer.validated_data))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            TeamReadSerializer(team).data, "Team created.", status.HTTP_201_CREATED
        )


class TeamDetailView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=TeamWriteSerializer, responses=TeamReadSerializer)
    def patch(self, request: Request, team_id) -> Response:
        team = get_team_or_response(request, team_id)
        if isinstance(team, Response):
            return team
        serializer = TeamWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            team = UpdateTeamUseCase().execute(team, dict(serializer.validated_data))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(TeamReadSerializer(team).data, "Team updated.")
