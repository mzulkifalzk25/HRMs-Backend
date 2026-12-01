from django.contrib import admin

from notifications.models import Announcement, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "recipient", "type", "title", "read")
    list_filter = ("organization", "type", "read")


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("created_at", "title", "audience_kind", "expires_on", "archived")
    list_filter = ("organization", "archived")
