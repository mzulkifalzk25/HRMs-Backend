from rest_framework import serializers

from departments.models import Department


class DepartmentReadSerializer(serializers.ModelSerializer):
    """Contract E: `{id, name, code, status, headcount}` (headcount = active people)."""

    headcount = serializers.IntegerField(read_only=True)

    class Meta:
        model = Department
        fields = ["id", "name", "code", "status", "headcount"]
        read_only_fields = fields
