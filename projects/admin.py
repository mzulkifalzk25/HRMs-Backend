from django.contrib import admin

from projects.models import Project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "senior_pm", "associate_pm", "status", "organization")
    list_filter = ("organization", "status")
    search_fields = ("code", "name")
    filter_horizontal = ("teams", "members")
