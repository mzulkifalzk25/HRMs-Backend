from django.urls import path

from teams.api.views.team_views import TeamDetailView, TeamListCreateView

app_name = "teams"

urlpatterns = [
    path("teams/", TeamListCreateView.as_view(), name="teams"),
    path("teams/<uuid:team_id>/", TeamDetailView.as_view(), name="team-detail"),
]
