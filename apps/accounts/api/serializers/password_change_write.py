from rest_framework import serializers

from apps.accounts.domain.rules import PASSWORD_MAX_LENGTH


class PasswordChangeWriteSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, trim_whitespace=False)
    new_password = serializers.CharField(
        min_length=8, max_length=PASSWORD_MAX_LENGTH, trim_whitespace=False
    )
