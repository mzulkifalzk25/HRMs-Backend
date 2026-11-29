from rest_framework import serializers

from apps.accounts.domain.rules import PASSWORD_MAX_LENGTH


class TokenWriteSerializer(serializers.Serializer):
    """Validate a reset or invitation link."""

    token = serializers.CharField(max_length=200)


class TokenPasswordWriteSerializer(TokenWriteSerializer):
    """Confirm a reset / accept an invitation: the link token plus the new password."""

    password = serializers.CharField(
        min_length=8, max_length=PASSWORD_MAX_LENGTH, trim_whitespace=False
    )
