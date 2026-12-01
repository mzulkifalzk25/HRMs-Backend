from rest_framework import serializers

from notifications.domain.rules import BODY_MAX, BODY_MIN, TITLE_MAX, TITLE_MIN
from notifications.models import AudienceKind


class AudienceSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=AudienceKind.choices)
    ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)


class AnnouncementWriteSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=TITLE_MIN, max_length=TITLE_MAX)
    body = serializers.CharField(min_length=BODY_MIN, max_length=BODY_MAX)
    audience = AudienceSerializer()
    expires_on = serializers.DateField(required=False, allow_null=True, default=None)
