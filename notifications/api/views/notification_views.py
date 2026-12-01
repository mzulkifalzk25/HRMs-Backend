"""Notifications (H1-H6): each person sees only their own."""

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser
from notifications.api.filters.notifications import NotificationFilter
from notifications.api.serializers.notification_read import (
    NotificationReadSerializer,
    PreferencesSerializer,
)
from notifications.use_cases.notifications import (
    GetPreferencesUseCase,
    ListNotificationsUseCase,
    MarkAllReadUseCase,
    MarkReadUseCase,
    UnreadCountUseCase,
    UpdatePreferencesUseCase,
)
from shared.pagination import StandardPagination
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class NotificationListView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=NotificationReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            notifications = ListNotificationsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        filtered = NotificationFilter(request.query_params, queryset=notifications, request=request)
        if not filtered.is_valid():
            return use_case_error_response(ValueError("The filters are not valid."))
        paginator = StandardPagination()
        page = paginator.paginate_queryset(filtered.qs, request, view=self)
        data = NotificationReadSerializer(page, many=True).data
        return paginator.get_paginated_response(data, message="Notifications.")


class UnreadCountView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=None)
    def get(self, request: Request) -> Response:
        return success_response({"count": UnreadCountUseCase().execute(request.user)}, "Unread.")


class MarkReadView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(request=None, responses=NotificationReadSerializer)
    def post(self, request: Request, notification_id) -> Response:
        try:
            notification = MarkReadUseCase().execute(request.user, notification_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(NotificationReadSerializer(notification).data, "Marked read.")


class MarkAllReadView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(request=None, responses=None)
    def post(self, request: Request) -> Response:
        updated = MarkAllReadUseCase().execute(request.user)
        return success_response({"updated": updated}, "All marked read.")


class PreferencesView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=PreferencesSerializer)
    def get(self, request: Request) -> Response:
        muted = GetPreferencesUseCase().execute(request.user)
        return success_response({"muted": muted}, "Preferences.")

    @extend_schema(request=PreferencesSerializer, responses=PreferencesSerializer)
    def put(self, request: Request) -> Response:
        serializer = PreferencesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            muted = UpdatePreferencesUseCase().execute(
                request.user, serializer.validated_data["muted"]
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response({"muted": muted}, "Preferences updated.")
