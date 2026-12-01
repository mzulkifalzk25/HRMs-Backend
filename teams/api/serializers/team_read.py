from rest_framework import serializers

from teams.models import Team


class TeamReadSerializer(serializers.ModelSerializer):
    """Contract E: `{id, name, department_id, team_lead_id, member_ids, status}`."""

    member_ids = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = ["id", "name", "department_id", "team_lead_id", "member_ids", "status"]
        read_only_fields = fields

    def get_member_ids(self, team: Team) -> list[str]:
        return sorted(str(m.pk) for m in team.members.all())
