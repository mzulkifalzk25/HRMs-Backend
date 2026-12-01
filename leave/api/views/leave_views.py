"""Leave and approvals (G1-G12)."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from leave.api.filters.requests import LeaveRequestFilter
from leave.api.serializers.leave_read import (
    BalanceSerializer,
    InboxItemSerializer,
    LeaveRequestDetailSerializer,
    LeaveRequestListSerializer,
    LedgerEntrySerializer,
)
from leave.api.serializers.leave_write import (
    ActionWriteSerializer,
    AllocationWriteSerializer,
    BalanceQuerySerializer,
    CancelWriteSerializer,
    InboxQuerySerializer,
    SubmitWriteSerializer,
)
from leave.models import ParticipantKind
from leave.use_cases.leave import (
    ActUseCase,
    AdjustAllocationUseCase,
    BalancesUseCase,
    CancelUseCase,
    GetRequestUseCase,
    InboxUseCase,
    LedgerUseCase,
    ListRequestsUseCase,
    MyRequestsUseCase,
    RoutePreviewUseCase,
    SubmitRequestUseCase,
    SummaryUseCase,
)
from shared.pagination import ExportPagination
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


def _detail(request: Request, item, message: str, code=status.HTTP_200_OK) -> Response:
    data = LeaveRequestDetailSerializer(item, context={"viewer": request.user}).data
    return success_response(data, message, code)


def _balance_query(request: Request) -> dict:
    query = BalanceQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    return {
        "employee_id": query.validated_data.get("employee"),
        "year": query.validated_data.get("year"),
    }


class BalancesView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=BalanceSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            balances = BalancesUseCase().execute(request.user, **_balance_query(request))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(BalanceSerializer(balances, many=True).data, "Balances.")


class LedgerView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=LedgerEntrySerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            entries = LedgerUseCase().execute(request.user, **_balance_query(request))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(LedgerEntrySerializer(entries, many=True).data, "Ledger.")


class AllocationView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=AllocationWriteSerializer, responses=LedgerEntrySerializer)
    def post(self, request: Request) -> Response:
        serializer = AllocationWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            entry = AdjustAllocationUseCase().execute(request.user, dict(serializer.validated_data))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            LedgerEntrySerializer(entry).data, "Allocation adjusted.", status.HTTP_201_CREATED
        )


class RoutePreviewView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=None)
    def get(self, request: Request) -> Response:
        try:
            route = RoutePreviewUseCase().execute(
                request.user, request.query_params.getlist("manager")
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        from employees.models import Employee

        ids = route.decider_ids + route.reviewer_ids + route.mandatory_recipient_ids
        names = {
            str(e.pk): e.user.full_name
            for e in Employee.objects.filter(pk__in=ids).select_related("user")
        }
        participants = (
            [(i, ParticipantKind.DECISION_MAKER, False) for i in route.decider_ids]
            + [(i, ParticipantKind.REVIEWER, False) for i in route.reviewer_ids]
            + [(i, ParticipantKind.RECIPIENT, True) for i in route.mandatory_recipient_ids]
        )
        data = {
            "routed_to": route.target,
            "manager_choices": route.manager_choices,
            "participants": [
                {"employee_id": i, "name": names.get(i, ""), "kind": k, "mandatory": m}
                for i, k, m in participants
            ],
            "problem": route.problem,
        }
        return success_response(data, "Route.")


class MyRequestsView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=LeaveRequestListSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            items = MyRequestsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(LeaveRequestListSerializer(items, many=True).data, "My leave.")


class RequestListCreateView(APIView):
    permission_classes = [IsAppUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @extend_schema(responses=LeaveRequestListSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            items = ListRequestsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        filtered = LeaveRequestFilter(request.query_params, queryset=items, request=request)
        if not filtered.is_valid():
            return use_case_error_response(ValueError("The filters are not valid."))
        paginator = ExportPagination()
        page = paginator.paginate_queryset(filtered.qs, request, view=self)
        data = LeaveRequestListSerializer(page, many=True).data
        return paginator.get_paginated_response(data, message="Leave requests.")

    @extend_schema(request=SubmitWriteSerializer, responses=LeaveRequestDetailSerializer)
    def post(self, request: Request) -> Response:
        serializer = SubmitWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = SubmitRequestUseCase().execute(request.user, dict(serializer.validated_data))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return _detail(request, item, "Leave requested.", status.HTTP_201_CREATED)


class RequestDetailView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=LeaveRequestDetailSerializer)
    def get(self, request: Request, request_id) -> Response:
        try:
            item = GetRequestUseCase().execute(request.user, request_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return _detail(request, item, "Leave request.")


class RequestActionView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(request=ActionWriteSerializer, responses=LeaveRequestDetailSerializer)
    def post(self, request: Request, request_id) -> Response:
        serializer = ActionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            item = ActUseCase().execute(
                request.user,
                request_id,
                action=data["action"],
                comment=data.get("comment"),
                version=data["version"],
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return _detail(request, item, "Action recorded.")


class RequestCancelView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(request=CancelWriteSerializer, responses=LeaveRequestDetailSerializer)
    def post(self, request: Request, request_id) -> Response:
        serializer = CancelWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            item = CancelUseCase().execute(
                request.user, request_id, reason=data.get("reason"), version=data["version"]
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return _detail(request, item, "Leave cancelled.")


class InboxView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=InboxItemSerializer(many=True))
    def get(self, request: Request) -> Response:
        query = InboxQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        try:
            items = InboxUseCase().execute(request.user, query.validated_data["tab"])
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        stages = {item.pk: stage for item, stage in items}
        data = InboxItemSerializer(
            [item for item, _ in items], many=True, context={"stages": stages}
        ).data
        return success_response(data, "Approvals.")


class SummaryView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=None)
    def get(self, request: Request) -> Response:
        try:
            summary = SummaryUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(summary, "Leave summary.")
