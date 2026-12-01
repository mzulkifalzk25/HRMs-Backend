from rest_framework import serializers

from employees.models import Designation


class DesignationReadSerializer(serializers.ModelSerializer):
    """Contract E: `{id, title, status, headcount}` (headcount = active people)."""

    headcount = serializers.IntegerField(read_only=True)

    class Meta:
        model = Designation
        fields = ["id", "title", "status", "headcount"]
        read_only_fields = fields
