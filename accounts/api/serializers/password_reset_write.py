from rest_framework import serializers


class PasswordResetRequestWriteSerializer(serializers.Serializer):
    email = serializers.EmailField()
