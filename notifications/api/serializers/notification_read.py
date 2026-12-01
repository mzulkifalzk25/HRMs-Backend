from rest_framework import serializers

from notifications.domain.rules import audience_label
from notifications.models import Announcement, Notification


class NotificationReadSerializer(serializers.ModelSerializer):
    """H.1. Empty body/link/actor are returned as null."""

    body = serializers.SerializerMethodField()
    link = serializers.SerializerMethodField()
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ["id", "type", "title", "body", "link", "actor_name", "created_at", "read"]
        read_only_fields = fields

    def get_body(self, notification: Notification) -> str | None:
        return notification.body or None

    def get_link(self, notification: Notification) -> str | None:
        return notification.link or None

    def get_actor_name(self, notification: Notification) -> str | None:
        return notification.actor_name or None


class PreferencesSerializer(serializers.Serializer):
    muted = serializers.ListField(child=serializers.CharField())


class AnnouncementReadSerializer(serializers.ModelSerializer):
    audience = serializers.SerializerMethodField()
    audience_label = serializers.SerializerMethodField()
    author_name = serializers.CharField(source="author.full_name")

    class Meta:
        model = Announcement
        fields = [
            "id",
            "title",
            "body",
            "audience",
            "audience_label",
            "author_name",
            "created_at",
            "expires_on",
            "archived",
        ]
        read_only_fields = fields

    def _targets(self, announcement: Announcement):
        if announcement.audience_kind == "departments":
            return sorted(announcement.departments.all(), key=lambda d: d.name)
        if announcement.audience_kind == "teams":
            return sorted(announcement.teams.all(), key=lambda t: t.name)
        return []

    def get_audience(self, announcement: Announcement) -> dict:
        ids = [str(t.pk) for t in self._targets(announcement)]
        return {"kind": announcement.audience_kind, "ids": ids}

    def get_audience_label(self, announcement: Announcement) -> str:
        names = [t.name for t in self._targets(announcement)]
        return audience_label(announcement.audience_kind, names)
