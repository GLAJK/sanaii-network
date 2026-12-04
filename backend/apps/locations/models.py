"""Location and AI-supported Egyptian city models."""
from django.db import models

from apps.common.models import TimeStampedUUIDModel


class SupportedCity(TimeStampedUUIDModel):
    """Cities directly supported by the AI service coordinate/pricing dictionary."""

    name_ar = models.CharField(max_length=100, unique=True, db_index=True)
    name_en = models.CharField(max_length=100, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "locations_supported_city"
        ordering = ("name_ar",)

    def __str__(self) -> str:
        return self.name_ar


class Location(TimeStampedUUIDModel):
    """Structured Egyptian geographic location with coordinates."""

    city = models.CharField(max_length=100, db_index=True)
    district = models.CharField(max_length=120, blank=True, db_index=True)
    address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    is_ai_supported_city = models.BooleanField(default=False)

    class Meta:
        db_table = "locations_location"
        indexes = [
            models.Index(fields=["city", "district"]),
        ]

    def __str__(self) -> str:
        parts = [p for p in (self.city, self.district) if p]
        return " - ".join(parts)
