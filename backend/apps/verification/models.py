"""Craftsman National-ID verification and Company verification models."""
from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedUUIDModel
from apps.common.validators import validate_document_file, validate_egyptian_phone


class ApplicationStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under Review"
    NEEDS_MORE_DOCUMENTS = "needs_more_documents", "Needs More Documents"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class CraftsmanApplication(TimeStampedUUIDModel):
    """Craftsman identity & trade verification application. Never stores raw national ID numbers."""

    craftsman = models.ForeignKey(
        "profiles.CraftsmanProfile",
        on_delete=models.CASCADE,
        related_name="applications",
    )
    full_name = models.CharField(max_length=150)
    birth_date = models.DateField()
    gender = models.CharField(max_length=10, choices=[("male", "Male"), ("female", "Female")])
    governorate = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, validators=[validate_egyptian_phone])

    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        related_name="craftsman_applications",
    )
    subcategory = models.ForeignKey(
        "categories.Subcategory",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="craftsman_applications",
    )
    experience_years = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(70)])
    skills_snapshot = models.JSONField(default=list, blank=True)

    # Keyed HMAC-SHA256 digest of the 14-digit national ID (never raw national ID)
    national_id_hmac = models.CharField(max_length=64, db_index=True)

    # Encrypted private storage reference (never public MEDIA_ROOT)
    encrypted_id_image_key = models.CharField(max_length=255, blank=True)
    id_image_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    id_image_purged_at = models.DateTimeField(null=True, blank=True)

    # AI decision-support outputs (sanitized; never auto-approves)
    ai_verification_result = models.JSONField(default=dict, blank=True)
    ai_trust_score = models.PositiveSmallIntegerField(null=True, blank=True)
    ai_recommendation = models.CharField(max_length=64, blank=True)

    status = models.CharField(
        max_length=30,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.SUBMITTED,
        db_index=True,
    )
    assigned_sub_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_applications",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_craftsman_applications",
    )
    admin_notes = models.TextField(blank=True)
    decision_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "verification_craftsman_application"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["national_id_hmac"],
                condition=Q(status__in=["submitted", "under_review", "needs_more_documents", "approved"]),
                name="uniq_active_national_id_hmac",
            ),
        ]
        indexes = [
            models.Index(fields=["category", "status"]),
            models.Index(fields=["craftsman", "status"]),
        ]

    def __str__(self) -> str:
        return f"CraftsmanApp<{self.id} {self.category.slug} [{self.status}]>"


class ApplicationDocument(TimeStampedUUIDModel):
    """Supporting experience/proof documents uploaded for a craftsman application."""

    application = models.ForeignKey(
        CraftsmanApplication,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    document_type = models.CharField(max_length=60, default="proof_of_experience")
    file = models.FileField(upload_to="verification/supporting/", validators=[validate_document_file])
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "verification_application_document"


class CompanyVerification(TimeStampedUUIDModel):
    """Separate corporate verification workflow for Company accounts."""

    company = models.ForeignKey(
        "companies.CompanyProfile",
        on_delete=models.CASCADE,
        related_name="verifications",
    )
    business_registration_number = models.CharField(max_length=80)
    tax_card_number = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=30,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.SUBMITTED,
        db_index=True,
    )
    assigned_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_company_verifications",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_company_verifications",
    )
    admin_notes = models.TextField(blank=True)
    decision_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "verification_company_verification"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["company", "status"]),
        ]

    def __str__(self) -> str:
        return f"CompanyVerification<{self.company} [{self.status}]>"


class CompanyVerificationDocument(TimeStampedUUIDModel):
    verification = models.ForeignKey(
        CompanyVerification,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    document_type = models.CharField(max_length=60)
    file = models.FileField(upload_to="verification/company_docs/", validators=[validate_document_file])
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "verification_company_document"
