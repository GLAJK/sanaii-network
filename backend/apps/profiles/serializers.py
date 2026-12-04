"""Serializers for customer, craftsman, service area, and public discovery."""
from rest_framework import serializers

from apps.categories.serializers import CategorySerializer, SubcategorySerializer
from apps.common.validators import validate_egyptian_phone
from apps.locations.serializers import LocationSerializer
from apps.portfolios.serializers import (
    CertificateSerializer,
    CraftsmanSkillSerializer,
    PortfolioItemSerializer,
)

from .models import CraftsmanProfile, CraftsmanServiceArea, CustomerProfile


class CraftsmanServiceAreaSerializer(serializers.ModelSerializer):
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)

    class Meta:
        model = CraftsmanServiceArea
        fields = ("id", "city", "district", "address", "latitude", "longitude", "radius_km", "is_primary")
        read_only_fields = ("id",)


class CustomerProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    location = LocationSerializer(required=False)
    phone = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = CustomerProfile
        fields = ("id", "email", "full_name", "photo", "phone", "location", "created_at", "updated_at")
        read_only_fields = ("id", "email", "created_at", "updated_at")

    def validate_phone(self, value):
        return validate_egyptian_phone(value) if value else ""


class CraftsmanPrivateProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    category = CategorySerializer(read_only=True)
    subcategory = SubcategorySerializer(read_only=True)
    category_slug = serializers.CharField(write_only=True, required=False)
    subcategory_slug = serializers.CharField(write_only=True, required=False)
    home_location = LocationSerializer(required=False)
    service_areas = CraftsmanServiceAreaSerializer(many=True, read_only=True)
    skills = CraftsmanSkillSerializer(many=True, read_only=True)
    certificates = CertificateSerializer(many=True, read_only=True)

    class Meta:
        model = CraftsmanProfile
        fields = (
            "id",
            "email",
            "full_name",
            "photo",
            "headline",
            "bio",
            "category",
            "subcategory",
            "category_slug",
            "subcategory_slug",
            "experience_years",
            "available_now",
            "next_available_days",
            "price_level",
            "home_location",
            "service_areas",
            "skills",
            "certificates",
            # Read-only server-computed metrics
            "is_verified",
            "verified_at",
            "average_rating",
            "review_count",
            "response_min",
            "completion_rate",
            "factory_jobs_count",
            "profile_completeness",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "email",
            "is_verified",
            "verified_at",
            "average_rating",
            "review_count",
            "response_min",
            "completion_rate",
            "factory_jobs_count",
            "profile_completeness",
            "created_at",
            "updated_at",
        )


class CraftsmanPublicSerializer(serializers.ModelSerializer):
    """Public-safe craftsman representation (excludes private email/phone/raw home address)."""

    category_slug = serializers.CharField(source="category.slug", read_only=True, default=None)
    category_name_ar = serializers.CharField(source="category.name_ar", read_only=True, default=None)
    subcategory_slug = serializers.CharField(source="subcategory.slug", read_only=True, default=None)
    subcategory_name_ar = serializers.CharField(source="subcategory.name_ar", read_only=True, default=None)
    service_areas = CraftsmanServiceAreaSerializer(many=True, read_only=True)
    skills = CraftsmanSkillSerializer(many=True, read_only=True)
    certificates = CertificateSerializer(many=True, read_only=True)
    portfolio_items = PortfolioItemSerializer(many=True, read_only=True)
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = CraftsmanProfile
        fields = (
            "id",
            "full_name",
            "photo",
            "headline",
            "bio",
            "category_slug",
            "category_name_ar",
            "subcategory_slug",
            "subcategory_name_ar",
            "experience_years",
            "available_now",
            "next_available_days",
            "price_level",
            "is_verified",
            "verified_at",
            "average_rating",
            "review_count",
            "response_min",
            "completion_rate",
            "profile_completeness",
            "service_areas",
            "skills",
            "certificates",
            "portfolio_items",
            "distance_km",
        )

    def get_distance_km(self, obj) -> float | None:
        return getattr(obj, "computed_distance_km", None)


class ProfileAssistantRequestSerializer(serializers.Serializer):
    use_llm = serializers.BooleanField(default=False)
