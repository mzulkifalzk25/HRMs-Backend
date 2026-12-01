from rest_framework import serializers

from teams.domain.rules import NAME_MAX_LENGTH, NAME_MIN_LENGTH
from teams.models import TeamStatus


class TeamWriteSerializer(serializers.Serializer):
    """POST: name, department_id required. PATCH (partial): any field, incl. status."""

    name = serializers.CharField(min_length=NAME_MIN_LENGTH, max_length=NAME_MAX_LENGTH)
    department_id = serializers.UUIDField()
    team_lead_id = serializers.UUIDField(required=False, allow_null=True)
    member_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    status = serializers.ChoiceField(choices=TeamStatus.choices, required=False)

    def validate(self, attrs):
        if self.partial and not attrs:
            raise serializers.ValidationError("Send at least one field to change.")
        if not self.partial:
            attrs.pop("status", None)  # new teams start active
        return attrs
