from rest_framework import serializers

from imports.models import ImportType


class UploadWriteSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=ImportType.choices)
    file = serializers.FileField(allow_empty_file=True)


class DryRunWriteSerializer(serializers.Serializer):
    mapping = serializers.DictField(child=serializers.CharField(allow_null=True, allow_blank=True))
    update_existing = serializers.BooleanField(default=False)
