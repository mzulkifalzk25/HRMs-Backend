from rest_framework import serializers

from apps.accounts.api.serializers.user_read import UserReadSerializer


class SessionReadSerializer(serializers.Serializer):
    """Login / refresh / password change result: access token + user (refresh is a cookie)."""

    access = serializers.CharField()
    user = UserReadSerializer()
