"""Audit log (contract L): HR only, read-only, no export (provisional D-097, Q-AUD-01)."""

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsHRAdmin
from audit.api.filters.entries import AuditEntryFilter
from audit.api.serializers.entry_read import AuditActorReadSerializer, AuditEntryReadSerializer
from audit.use_cases.list_entries import ListAuditActorsUseCase, ListAuditEntriesUseCase
from shared.pagination import StandardPagination
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class AuditListView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(responses=AuditEntryReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            entries = ListAuditEntriesUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        filtered = AuditEntryFilter(request.query_params, queryset=entries, request=request)
        if not filtered.is_valid():
            return use_case_error_response(ValueError("The filters are not valid."))
        paginator = StandardPagination()
        page = paginator.paginate_queryset(filtered.qs, request, view=self)
        data = AuditEntryReadSerializer(page, many=True).data
        return paginator.get_paginated_response(data, message="Audit entries.")


class AuditActorsView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(responses=AuditActorReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            actors = ListAuditActorsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(actors, "Audit actors.")
