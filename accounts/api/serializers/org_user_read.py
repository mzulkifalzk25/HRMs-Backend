from rest_framework import serializers

from accounts.domain.rules import user_status
from accounts.models import User


class OrgUserReadSerializer(serializers.ModelSerializer):
    """A person of the organization as HR sees them in user management."""

    status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "department_id",
            "status",
            "last_login",
            "created_at",
        ]
        read_only_fields = fields

    def get_status(self, user: User) -> str:
        return user_status(user)
