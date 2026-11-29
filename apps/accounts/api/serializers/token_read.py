from rest_framework import serializers


class TokenStatusReadSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["valid", "invalid", "expired", "used"])
    email = serializers.EmailField(allow_null=True)
