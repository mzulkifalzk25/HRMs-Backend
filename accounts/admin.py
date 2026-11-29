from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from accounts.models import InvitationToken, PasswordResetToken, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Platform view of all accounts. Organizations and their first HR user are created through
    the organization onboarding form; HR invites everyone else through the API."""

    ordering = ("email",)
    list_display = ("email", "organization", "role", "is_active", "is_deleted")
    list_filter = ("organization", "role", "is_active", "is_deleted", "is_staff")
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Person", {"fields": ("organization", "first_name", "last_name", "role")}),
        ("Status", {"fields": ("is_active", "deactivated_at", "is_deleted", "deleted_at")}),
        ("Admin access", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "organization",
                    "email",
                    "first_name",
                    "last_name",
                    "role",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


@admin.register(InvitationToken, PasswordResetToken)
class OneTimeTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "expires_at", "used_at", "created_at")
    readonly_fields = ("user", "token_hash", "expires_at", "used_at", "created_at")
