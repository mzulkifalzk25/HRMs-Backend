from django.urls import path

from projects.api.views.project_views import ProjectDetailView, ProjectListCreateView

app_name = "projects"

urlpatterns = [
    path("projects/", ProjectListCreateView.as_view(), name="projects"),
    path("projects/<uuid:project_id>/", ProjectDetailView.as_view(), name="project-detail"),
]
