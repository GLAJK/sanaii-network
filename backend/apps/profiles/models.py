"""Customer, Craftsman, and Service Area models."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedUUIDModel
from apps.common.validators import validate_egyptian_phone, validate_image_file


class CustomerProfile(TimeStampedUUIDModel):
    """Profile for individual customers hiring craftsmen."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer_profile",
    )
    full_name = models.CharField(max_length=150, blank=True)
    photo = models.ImageField(
        upload_to="profiles/customers/",
        validators=[validate_image_file],
        null=True,
        blank=True,
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        validators=[validate_egyptian_phone],
    )
    location = models.ForeignKey(
        "locations.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_profiles",
    )
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "profiles_customer_profile"

    def __str__(self) -> str:
        return self.full_name or self.user.email


class CraftsmanProfile(TimeStampedUUIDModel):
    """Professional profile for skilled craftsmen."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="craftsman_profile",
    )
    full_name = models.CharField(max_length=150, blank=True)
    photo = models.ImageField(
        upload_to="profiles/craftsmen/",
        validators=[validate_image_file],
        null=True,
        blank=True,
    )
    headline = models.CharField(max_length=160, blank=True)
    bio = models.TextField(blank=True)
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="craftsmen",
    )
    subcategory = models.ForeignKey(
        "categories.Subcategory",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="craftsmen",
    )
    experience_years = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(70)])
    available_now = models.BooleanField(default=True, db_index=True)
    next_available_days = models.PositiveSmallIntegerField(default=0)
    price_level = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0.40")), MaxValueValidator(Decimal("2.50"))],
        help_text="Normalized relative price factor (1.0 = market median; not an EGP figure).",
    )
    home_location = models.ForeignKey(
        "locations.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="craftsmen_home",
    )

    # Server-derived / administrative fields (never directly editable by craftsman)
    is_verified = models.BooleanField(default=False, db_index=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.00"), db_index=True)
    review_count = models.PositiveIntegerField(default=0)
    response_min = models.PositiveIntegerField(default=30)
    completion_rate = models.DecimalField(max_digits=4, decimal_places=3, default=Decimal("1.000"))
    factory_jobs_count = models.PositiveIntegerField(default=0)
    profile_completeness = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "profiles_craftsman_profile"
        indexes = [
            models.Index(fields=["category", "subcategory", "is_verified", "available_now"]),
            models.Index(fields=["average_rating", "is_verified"]),
        ]

    def __str__(self) -> str:
        return self.full_name or self.user.email


class CraftsmanServiceArea(TimeStampedUUIDModel):
    """Geographic areas served by a craftsman (independent of home address)."""

    craftsman = models.ForeignKey(
        CraftsmanProfile,
        on_delete=models.CASCADE,
        related_name="service_areas",
    )
    city = models.CharField(max_length=100, db_index=True)
    district = models.CharField(max_length=120, blank=True, db_index=True)
    address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    radius_km = models.PositiveSmallIntegerField(default=15, validators=[MinValueValidator(1), MaxValueValidator(200)])
    is_primary = models.BooleanField(default=False)

    class Meta:
        db_table = "profiles_craftsman_service_area"
        indexes = [
            models.Index(fields=["craftsman", "city"]),
        ]

    def __str__(self) -> str:
        return f"{self.craftsman} @ {self.city}"
