"""Company profile model."""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedUUIDModel
from apps.common.validators import validate_egyptian_phone, validate_image_file


class CompanyProfile(TimeStampedUUIDModel):
    """Corporate client account profile (factories, workshops, contracting firms)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_profile",
    )
    company_name = models.CharField(max_length=200, blank=True)
    logo = models.ImageField(
        upload_to="profiles/companies/",
        validators=[validate_image_file],
        null=True,
        blank=True,
    )
    description = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(
        max_length=20,
        blank=True,
        validators=[validate_egyptian_phone],
    )
    business_location = models.ForeignKey(
        "locations.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="company_profiles",
    )
    industry_sector = models.CharField(max_length=120, blank=True)
    commercial_registration_number = models.CharField(max_length=64, blank=True)
    tax_number = models.CharField(max_length=64, blank=True)

    # Server-controlled verification flag (never writable by client serializers)
    is_verified = models.BooleanField(default=False, db_index=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "companies_company_profile"

    def __str__(self) -> str:
        return self.company_name or self.user.email
