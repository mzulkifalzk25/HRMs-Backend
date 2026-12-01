"""Announcements (H7-H9): everyone reads what reaches them; HR publishes and archives."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from notifications.api.serializers.announcement_write import AnnouncementWriteSerializer
from notifications.api.serializers.notification_read import AnnouncementReadSerializer
from notifications.use_cases.announcements import (
    ArchiveAnnouncementUseCase,
    ListAnnouncementsUseCase,
    PublishAnnouncementUseCase,
)
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class AnnouncementListCreateView(APIView):
    def get_permissions(self):
        return [IsAppUser()] if self.request.method == "GET" else [IsHRAdmin()]

    @extend_schema(responses=AnnouncementReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        include = request.query_params.get("include_inactive", "").lower() in ("true", "1")
        try:
            announcements = ListAnnouncementsUseCase().execute(
                request.user, include_inactive=include
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            AnnouncementReadSerializer(announcements, many=True).data, "Announcements."
        )

    @extend_schema(request=AnnouncementWriteSerializer, responses=AnnouncementReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = AnnouncementWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            announcement = PublishAnnouncementUseCase().execute(
                request.user, dict(serializer.validated_data)
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            AnnouncementReadSerializer(announcement).data,
            "Announcement published.",
            status.HTTP_201_CREATED,
        )


class AnnouncementArchiveView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=None, responses=AnnouncementReadSerializer)
    def post(self, request: Request, announcement_id) -> Response:
        try:
            announcement = ArchiveAnnouncementUseCase().execute(request.user, announcement_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            AnnouncementReadSerializer(announcement).data, "Announcement archived."
        )
