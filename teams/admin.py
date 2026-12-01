from django.contrib import admin

from teams.models import Team


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "team_lead", "status", "organization")
    list_filter = ("organization", "status")
    search_fields = ("name",)
    filter_horizontal = ("members",)
