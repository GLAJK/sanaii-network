from rest_framework import serializers

from apps.categories.models import Category, Subcategory
from apps.common.validators import validate_egyptian_phone

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True, default=None)
    trade_category_slug = serializers.CharField(source="trade_category.slug", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor_id",
            "actor_email",
            "action",
            "target_type",
            "target_id",
            "trade_category_slug",
            "metadata",
            "ip_address",
            "created_at",
        )


class AdminDecisionSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class ReportResolveSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["resolved", "dismissed", "under_review"], default="resolved")
    resolution_note = serializers.CharField(required=False, allow_blank=True, default="")


class ReviewModerateSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["publish", "hide", "reject"])
    note = serializers.CharField(required=False, allow_blank=True, default="")


class AdminCategoryCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "slug", "name_ar", "name_en", "is_active", "is_ai_supported", "sort_order")
        read_only_fields = ("id",)


class AdminCategoryUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("name_ar", "name_en", "is_active", "sort_order")


class AdminSubcategoryCreateSerializer(serializers.ModelSerializer):
    category_slug = serializers.SlugRelatedField(
        source="category",
        slug_field="slug",
        queryset=Category.objects.all(),
    )

    class Meta:
        model = Subcategory
        fields = ("id", "category_slug", "slug", "name_ar", "name_en", "is_active", "is_ai_supported")
        read_only_fields = ("id",)


class AdminSubcategoryUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subcategory
        fields = ("name_ar", "name_en", "is_active")


class SubAdminCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(max_length=150)
    category_slug = serializers.CharField()
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, allow_null=True)

    def validate_phone(self, value):
        return validate_egyptian_phone(value) if value else None


class UserSuspensionSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")
