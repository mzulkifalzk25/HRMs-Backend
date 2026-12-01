from rest_framework import serializers

from projects.domain.rules import (
    CODE_MAX_LENGTH,
    CODE_MIN_LENGTH,
    CODE_PATTERN,
    NAME_MAX_LENGTH,
    NAME_MIN_LENGTH,
)
from projects.models import ProjectStatus


class ProjectWriteSerializer(serializers.Serializer):
    """POST: name and code required. PATCH (partial): any field, incl. status."""

    name = serializers.CharField(min_length=NAME_MIN_LENGTH, max_length=NAME_MAX_LENGTH)
    code = serializers.CharField(min_length=CODE_MIN_LENGTH, max_length=CODE_MAX_LENGTH)
    senior_pm_id = serializers.UUIDField(required=False, allow_null=True)
    associate_pm_id = serializers.UUIDField(required=False, allow_null=True)
    team_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    status = serializers.ChoiceField(choices=ProjectStatus.choices, required=False)

    def validate_code(self, value: str) -> str:
        if not CODE_PATTERN.match(value.strip()):
            raise serializers.ValidationError("Use letters, digits and hyphens only.")
        return value

    def validate(self, attrs):
        if self.partial and not attrs:
            raise serializers.ValidationError("Send at least one field to change.")
        if not self.partial:
            attrs.pop("status", None)
        return attrs
