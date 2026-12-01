from rest_framework import serializers

from imports.domain.definitions import PREVIEW_ROWS
from imports.models import ImportJob, ImportRow


class ImportJobReadSerializer(serializers.ModelSerializer):
    """I.2 job. `sample_data` is always false on the real backend."""

    created_by_name = serializers.CharField(source="created_by.full_name")
    preview_rows = serializers.SerializerMethodField()
    sample_data = serializers.SerializerMethodField()

    class Meta:
        model = ImportJob
        fields = [
            "id",
            "type",
            "file_name",
            "file_size",
            "status",
            "created_at",
            "created_by_name",
            "columns",
            "preview_rows",
            "total_rows",
            "sample_data",
            "mapping",
            "update_existing",
            "summary",
            "executed_at",
        ]
        read_only_fields = fields

    def get_preview_rows(self, job: ImportJob) -> list[list[str]]:
        return job.cells[:PREVIEW_ROWS]

    def get_sample_data(self, job: ImportJob) -> bool:
        return False


class ImportRowReadSerializer(serializers.ModelSerializer):
    row = serializers.IntegerField(source="row_number")

    class Meta:
        model = ImportRow
        fields = ["row", "action", "key", "messages", "changes"]
        read_only_fields = fields
