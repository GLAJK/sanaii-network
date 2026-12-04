"""Trade category and subcategory models aligned with the AI microservice taxonomy."""
from django.db import models

from apps.common.models import TimeStampedUUIDModel


class Category(TimeStampedUUIDModel):
    """Top-level trade category (e.g. mechanics, electricity, plumbing)."""

    slug = models.SlugField(max_length=50, unique=True, db_index=True)
    name_ar = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_ai_supported = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "categories_category"
        ordering = ("sort_order", "slug")
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return f"{self.slug} ({self.name_ar})"


class Subcategory(TimeStampedUUIDModel):
    """Trade subcategory belonging to one Category."""

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="subcategories")
    slug = models.SlugField(max_length=50, unique=True, db_index=True)
    name_ar = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_ai_supported = models.BooleanField(default=True)

    class Meta:
        db_table = "categories_subcategory"
        ordering = ("category__sort_order", "slug")
        verbose_name_plural = "subcategories"

    def __str__(self) -> str:
        return f"{self.category.slug}.{self.slug} ({self.name_ar})"
