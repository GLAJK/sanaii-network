from rest_framework import serializers

from apps.common.validators import validate_egyptian_phone
from apps.locations.serializers import LocationSerializer

from .models import CompanyProfile


class CompanyPrivateProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    business_location = LocationSerializer(required=False)
    contact_phone = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = CompanyProfile
        fields = (
            "id",
            "email",
            "company_name",
            "logo",
            "description",
            "contact_email",
            "contact_phone",
            "business_location",
            "industry_sector",
            "commercial_registration_number",
            "tax_number",
            "is_verified",
            "verified_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "email", "is_verified", "verified_at", "created_at", "updated_at")

    def validate_contact_phone(self, value):
        return validate_egyptian_phone(value) if value else ""


class CompanyPublicSerializer(serializers.ModelSerializer):
    business_location = LocationSerializer(read_only=True)

    class Meta:
        model = CompanyProfile
        fields = (
            "id",
            "company_name",
            "logo",
            "description",
            "business_location",
            "industry_sector",
            "is_verified",
            "verified_at",
        )
