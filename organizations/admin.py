from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.views.decorators.http import require_POST

from accounts.models import Role
from accounts.queries import org_users
from organizations.domain.rules import DEFAULT_TIMEZONE
from organizations.models import Organization
from organizations.use_cases.onboarding.create import CreateOrganizationUseCase
from organizations.use_cases.onboarding.resend_hr_invitation import ResendHrInvitationUseCase
from shared.exceptions import DomainError


class OnboardingForm(forms.Form):
    """New organization and its first HR Administrator, in one step."""

    name = forms.CharField(max_length=150)
    slug = forms.SlugField(max_length=60, required=False, help_text="Leave empty to use the name.")
    contact_email = forms.EmailField()
    timezone = forms.CharField(max_length=64, initial=DEFAULT_TIMEZONE)
    hr_first_name = forms.CharField(max_length=150, label="HR first name")
    hr_last_name = forms.CharField(max_length=150, label="HR last name")
    hr_email = forms.EmailField(label="HR email (their login)")


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    """Platform administration of tenants. Adding goes through the onboarding form."""

    list_display = ("name", "slug", "status", "timezone", "contact_email", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "slug", "contact_email")
    readonly_fields = ("slug", "created_at", "updated_at")
    fields = ("name", "slug", "contact_email", "timezone", "status", "created_at", "updated_at")
    actions = ["resend_hr_invitation"]
    change_form_template = "admin/organizations/organization/change_form.html"

    def get_urls(self):
        resend = self.admin_site.admin_view(require_POST(self.resend_credentials_view))
        return [
            path(
                "<path:object_id>/resend-credentials/",
                resend,
                name="organizations_organization_resend_credentials",
            ),
            *super().get_urls(),
        ]

    def change_view(self, request, object_id, form_url="", extra_context=None):
        organization = self.get_object(request, object_id)
        if organization is not None:
            extra_context = {
                **(extra_context or {}),
                "hr_admins": org_users(organization)
                .filter(role=Role.HR_ADMIN, deactivated_at__isnull=True)
                .order_by("email"),
                "email_delivery": email_delivery(),
            }
        return super().change_view(request, object_id, form_url, extra_context)

    def resend_credentials_view(self, request: HttpRequest, object_id: str) -> HttpResponse:
        """Same as the list action, for one organization, from its change page."""
        organization = get_object_or_404(Organization, pk=object_id)
        if not self.has_change_permission(request, organization):
            raise PermissionDenied
        sent = ResendHrInvitationUseCase().execute(organization)
        if sent:
            self.message_user(
                request,
                f"New login credentials were emailed to {sent} HR Administrator(s) of "
                f"{organization}. Their previous temporary password no longer works.",
                messages.SUCCESS,
            )
        else:
            self.message_user(
                request,
                f"Nothing sent: every HR Administrator of {organization} has already chosen "
                'their own password. They can use "Forgot password" on the login page.',
                messages.WARNING,
            )
        return HttpResponseRedirect(
            reverse("admin:organizations_organization_change", args=[organization.pk])
        )

    def add_view(self, request: HttpRequest, form_url="", extra_context=None) -> HttpResponse:
        if not self.has_add_permission(request):
            return HttpResponseRedirect(reverse("admin:index"))
        form = OnboardingForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            try:
                result = CreateOrganizationUseCase().execute(**form.cleaned_data)
            except DomainError as exc:
                form.add_error(None, exc.message)
            else:
                self.message_user(
                    request,
                    f"{result.organization} created. Login credentials were emailed to "
                    f"{result.hr_user.email}.",
                    messages.SUCCESS,
                )
                return HttpResponseRedirect(
                    reverse(
                        "admin:organizations_organization_change", args=[result.organization.pk]
                    )
                )
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Onboard an organization",
            "form": form,
        }
        return TemplateResponse(request, "admin/organizations/organization/onboard.html", context)

    @admin.action(description="Resend login credentials to pending HR Administrators")
    def resend_hr_invitation(self, request: HttpRequest, queryset) -> None:
        sent = sum(ResendHrInvitationUseCase().execute(org) for org in queryset)
        self.message_user(
            request, f"Credentials sent to {sent} HR Administrator(s).", messages.SUCCESS
        )


def email_delivery() -> str:
    """Where credential emails go with the current settings (shown on the change page)."""
    if settings.EMAIL_BACKEND.endswith("smtp.EmailBackend"):
        return (
            f"SMTP is configured ({settings.EMAIL_HOST}), so the email goes to the person's real "
            f"inbox, sent from {settings.DEFAULT_FROM_EMAIL}."
        )
    if settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
        return (
            "No SMTP server is configured (EMAIL_HOST is empty), so the email is printed in the "
            "terminal running the server instead of being sent."
        )
    return f"Emails are handled by {settings.EMAIL_BACKEND}."
