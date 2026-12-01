from rest_framework import serializers

from leave.domain.services.requests import allowed_for
from leave.models import LeaveLedgerEntry, LeaveRequest


class LeaveRequestListSerializer(serializers.ModelSerializer):
    """List item (G.3): the detail without workflow fields."""

    employee_name = serializers.CharField(source="employee.user.full_name")
    department_name = serializers.SerializerMethodField()
    attachment = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        fields = [
            "id",
            "employee_id",
            "employee_name",
            "department_name",
            "leave_type",
            "start_date",
            "end_date",
            "requested_days",
            "reason",
            "status",
            "backdated",
            "attachment",
            "submitted_at",
        ]
        read_only_fields = fields

    def get_department_name(self, request: LeaveRequest) -> str | None:
        department = request.employee.user.department
        return department.name if department else None

    def get_attachment(self, request: LeaveRequest) -> dict | None:
        if not request.attachment_name:
            return None
        return {
            "name": request.attachment_name,
            "size": request.attachment_size,
            "content_type": request.attachment_content_type,
        }


class InboxItemSerializer(LeaveRequestListSerializer):
    stage = serializers.SerializerMethodField()

    class Meta(LeaveRequestListSerializer.Meta):
        fields = [*LeaveRequestListSerializer.Meta.fields, "stage"]
        read_only_fields = fields

    def get_stage(self, request: LeaveRequest) -> str:
        return self.context["stages"][request.pk]


class LeaveRequestDetailSerializer(LeaveRequestListSerializer):
    """Detail with workflow, participants, timeline and the caller's `allowed_actions`."""

    participants = serializers.SerializerMethodField()
    actions = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta(LeaveRequestListSerializer.Meta):
        fields = [
            *LeaveRequestListSerializer.Meta.fields,
            "version",
            "routed_to",
            "steps",
            "participants",
            "actions",
            "allowed_actions",
        ]
        read_only_fields = fields

    def get_participants(self, request: LeaveRequest) -> list[dict]:
        return [
            {
                "employee_id": str(p.employee_id),
                "name": p.employee.user.full_name,
                "kind": p.kind,
                "mandatory": p.mandatory,
            }
            for p in request.participants.all()
        ]

    def get_actions(self, request: LeaveRequest) -> list[dict]:
        at = serializers.DateTimeField()
        return [
            {
                "id": str(a.pk),
                "step_id": a.step_id,
                "actor_id": str(a.actor_id),
                "actor_name": a.actor.user.full_name,
                "kind": a.kind,
                "comment": a.comment or None,
                "at": at.to_representation(a.at),
            }
            for a in request.actions.all()
        ]

    def get_allowed_actions(self, request: LeaveRequest) -> list[str]:
        return allowed_for(request, self.context["viewer"])


class LedgerEntrySerializer(serializers.ModelSerializer):
    employee_id = serializers.CharField()
    request_id = serializers.SerializerMethodField()

    class Meta:
        model = LeaveLedgerEntry
        fields = [
            "id",
            "employee_id",
            "leave_type",
            "year",
            "kind",
            "days",
            "reason",
            "actor_name",
            "at",
            "request_id",
        ]
        read_only_fields = fields

    def get_request_id(self, entry: LeaveLedgerEntry) -> str | None:
        return str(entry.request_id) if entry.request_id else None


class BalanceSerializer(serializers.Serializer):
    leave_type = serializers.CharField()
    allocated = serializers.IntegerField()
    used = serializers.IntegerField()
    remaining = serializers.IntegerField()
