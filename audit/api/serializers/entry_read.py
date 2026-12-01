from rest_framework import serializers

from audit.models import AuditEntry


class AuditEntryReadSerializer(serializers.ModelSerializer):
    """Contract L: before/after are {label: display value} of the changed fields, or null."""

    class Meta:
        model = AuditEntry
        fields = [
            "id",
            "at",
            "actor_id",
            "actor_name",
            "action",
            "entity",
            "entity_id",
            "entity_label",
            "reason",
            "before",
            "after",
        ]
        read_only_fields = fields


class AuditActorReadSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()
