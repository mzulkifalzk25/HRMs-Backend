from rest_framework import serializers

from company_settings.domain.rules import (
    ADDRESS_MAX,
    ALLOCATION_MAX_DAYS,
    COMPANY_NAME_MAX,
    COMPANY_NAME_MIN,
    HOLIDAY_NAME_MAX,
    HOLIDAY_NAME_MIN,
    LEGAL_NAME_MAX,
    PHONE_PATTERN,
)
from company_settings.models import DecisionRule


class CompanyWriteSerializer(serializers.Serializer):
    company_name = serializers.CharField(min_length=COMPANY_NAME_MIN, max_length=COMPANY_NAME_MAX)
    legal_name = serializers.CharField(max_length=LEGAL_NAME_MAX, allow_blank=True, default="")
    contact_email = serializers.EmailField(allow_blank=True, default="")
    phone = serializers.CharField(allow_blank=True, default="")
    address = serializers.CharField(max_length=ADDRESS_MAX, allow_blank=True, default="")

    def validate_phone(self, value: str) -> str:
        value = value.strip()
        if value and not PHONE_PATTERN.match(value):
            raise serializers.ValidationError("Enter a valid phone number.")
        return value


def _days() -> serializers.IntegerField:
    return serializers.IntegerField(min_value=0, max_value=ALLOCATION_MAX_DAYS)


class DefaultAllocationWriteSerializer(serializers.Serializer):
    medical_sick = _days()
    casual = _days()
    annual = _days()


class ApprovalsWriteSerializer(serializers.Serializer):
    decision_rule = serializers.ChoiceField(choices=DecisionRule.choices)
    review_required = serializers.BooleanField()


class HolidayWriteSerializer(serializers.Serializer):
    date = serializers.DateField()
    name = serializers.CharField(min_length=HOLIDAY_NAME_MIN, max_length=HOLIDAY_NAME_MAX)
