from rest_framework import serializers

from accounts.domain.rules import ALL_ROLES


class OrgUserCreateWriteSerializer(serializers.Serializer):
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(choices=ALL_ROLES)


class OrgUserUpdateWriteSerializer(serializers.Serializer):
    """PATCH: any of the fields; email is fixed (it is the login)."""

    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False)
    role = serializers.ChoiceField(choices=ALL_ROLES, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Send at least one field to change.")
        return attrs
