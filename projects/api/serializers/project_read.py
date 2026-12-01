from rest_framework import serializers

from projects.models import Project


class ProjectReadSerializer(serializers.ModelSerializer):
    """Contract E: `{id, name, code, senior_pm_id, associate_pm_id, team_ids, status}`."""

    team_ids = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = ["id", "name", "code", "senior_pm_id", "associate_pm_id", "team_ids", "status"]
        read_only_fields = fields

    def get_team_ids(self, project: Project) -> list[str]:
        return sorted(str(t.pk) for t in project.teams.all())
