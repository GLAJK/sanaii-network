from rest_framework import serializers

from apps.categories.models import Category, Subcategory

from .models import Certificate, CraftsmanSkill, PortfolioImage, PortfolioItem


class CraftsmanSkillSerializer(serializers.ModelSerializer):
    category_slug = serializers.CharField(write_only=True, required=False, allow_null=True)
    subcategory_slug = serializers.CharField(write_only=True, required=False, allow_null=True)
    category = serializers.CharField(source="category.slug", read_only=True, default=None)
    subcategory = serializers.CharField(source="subcategory.slug", read_only=True, default=None)

    class Meta:
        model = CraftsmanSkill
        fields = ("id", "name", "category", "subcategory", "category_slug", "subcategory_slug", "created_at")
        read_only_fields = ("id", "category", "subcategory", "created_at")


class CertificateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Certificate
        fields = ("id", "title", "issuer", "issued_year", "document", "created_at")
        read_only_fields = ("id", "created_at")


class PortfolioImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioImage
        fields = ("id", "image", "caption", "sort_order", "created_at")
        read_only_fields = ("id", "created_at")


class PortfolioItemSerializer(serializers.ModelSerializer):
    images = PortfolioImageSerializer(many=True, read_only=True)
    category_slug = serializers.CharField(write_only=True, required=False, allow_null=True)
    subcategory_slug = serializers.CharField(write_only=True, required=False, allow_null=True)
    category = serializers.CharField(source="category.slug", read_only=True, default=None)
    subcategory = serializers.CharField(source="subcategory.slug", read_only=True, default=None)
    skill_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=CraftsmanSkill.objects.all(),
        write_only=True,
        required=False,
        source="skills",
    )
    skill_names = serializers.SlugRelatedField(source="skills", many=True, read_only=True, slug_field="name")

    class Meta:
        model = PortfolioItem
        fields = (
            "id",
            "title",
            "description",
            "category",
            "subcategory",
            "category_slug",
            "subcategory_slug",
            "skill_ids",
            "skill_names",
            "completed_year",
            "images",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "category", "subcategory", "skill_names", "images", "created_at", "updated_at")

    def validate(self, attrs):
        sub_slug = attrs.get("subcategory_slug")
        cat_slug = attrs.get("category_slug")
        if sub_slug:
            sub = Subcategory.objects.filter(slug=sub_slug, is_active=True).select_related("category").first()
            if not sub:
                raise serializers.ValidationError({"subcategory_slug": f"Unknown subcategory '{sub_slug}'."})
            if cat_slug and sub.category.slug != cat_slug:
                raise serializers.ValidationError({"subcategory_slug": "Subcategory does not match category."})
        elif cat_slug:
            if not Category.objects.filter(slug=cat_slug, is_active=True).exists():
                raise serializers.ValidationError({"category_slug": f"Unknown category '{cat_slug}'."})
        return attrs
