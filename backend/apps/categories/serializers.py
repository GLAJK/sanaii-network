"""Serializers for public category and subcategory listings."""
from rest_framework import serializers

from .models import Category, Subcategory


class SubcategorySerializer(serializers.ModelSerializer):
    category_slug = serializers.CharField(source="category.slug", read_only=True)

    class Meta:
        model = Subcategory
        fields = ("id", "slug", "name_ar", "name_en", "is_active", "is_ai_supported", "category_slug")


class CategorySerializer(serializers.ModelSerializer):
    subcategories = SubcategorySerializer(many=True, read_only=True)

    class Meta:
        model = Category
        fields = ("id", "slug", "name_ar", "name_en", "is_active", "is_ai_supported", "sort_order", "subcategories")
