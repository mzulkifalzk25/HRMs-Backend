from django import forms
from django.contrib import admin, messages
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse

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
