from rest_framework import serializers

from company_settings.models import CompanySettings, Holiday
from company_settings.queries import org_holidays


class HolidayReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = ["id", "date", "name"]
        read_only_fields = fields


class SettingsReadSerializer(serializers.ModelSerializer):
    """Contract K: the whole settings object, returned by every settings endpoint."""

    company = serializers.SerializerMethodField()
    approvals = serializers.SerializerMethodField()
    holidays = serializers.SerializerMethodField()
    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = CompanySettings
        fields = [
            "company",
            "default_allocation",
            "approvals",
            "holidays",
            "updated_at",
            "updated_by_name",
        ]
        read_only_fields = fields

    def get_company(self, settings: CompanySettings) -> dict[str, str]:
        return {
            "company_name": settings.company_name,
            "legal_name": settings.legal_name,
            "contact_email": settings.contact_email,
            "phone": settings.phone,
            "address": settings.address,
            "timezone": settings.organization.timezone,
        }

    def get_approvals(self, settings: CompanySettings) -> dict:
        return {
            "decision_rule": settings.decision_rule,
            "review_required": settings.review_required,
        }

    def get_holidays(self, settings: CompanySettings) -> list[dict]:
        return HolidayReadSerializer(org_holidays(settings.organization), many=True).data

    def get_updated_by_name(self, settings: CompanySettings) -> str | None:
        return settings.updated_by.full_name if settings.updated_by else None
