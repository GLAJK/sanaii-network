"""Job, company workforce request, and job image models."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedUUIDModel
from apps.common.validators import validate_image_file


class JobCreatorType(models.TextChoices):
    CUSTOMER = "customer", "Customer"
    COMPANY = "company", "Company"


class JobStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    OPEN = "open", "Open"
    MATCHING = "matching", "Matching"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"
    CLOSED = "closed", "Closed"


class Job(TimeStampedUUIDModel):
    """Unified job / workforce request model supporting both customers and companies."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="jobs",
    )
    creator_type = models.CharField(
        max_length=20,
        choices=JobCreatorType.choices,
        db_index=True,
    )
    title = models.CharField(max_length=200)
    description = models.TextField()

    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="jobs",
    )
    subcategory = models.ForeignKey(
        "categories.Subcategory",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="jobs",
    )

    # Location
    city = models.CharField(max_length=100, db_index=True)
    district = models.CharField(max_length=120, blank=True)
    address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)

    # Job parameters
    urgency = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(0), MaxValueValidator(2)],
        help_text="0=relaxed, 1=normal, 2=urgent",
    )
    size_level = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(0), MaxValueValidator(2)],
        help_text="0=small, 1=medium, 2=large",
    )
    materials_included = models.BooleanField(default=False)

    # Budget (EGP informational range + normalized budget_level for AI matching)
    budget_min_egp = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    budget_max_egp = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    budget_level = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0.40")), MaxValueValidator(Decimal("2.00"))],
    )

    status = models.CharField(
        max_length=20,
        choices=JobStatus.choices,
        default=JobStatus.OPEN,
        db_index=True,
    )

    # AI classification metadata
    ai_status = models.CharField(max_length=30, default="not_run")
    ai_category = models.CharField(max_length=50, blank=True)
    ai_subcategory = models.CharField(max_length=50, blank=True)
    ai_confidence = models.FloatField(null=True, blank=True)
    ai_needs_clarification = models.BooleanField(default=False)
    ai_alternatives = models.JSONField(default=list, blank=True)
    ai_missing_details = models.JSONField(default=list, blank=True)
    ai_follow_up_questions = models.JSONField(default=list, blank=True)
    ai_extracted = models.JSONField(default=dict, blank=True)
    ai_classification_overridden = models.BooleanField(default=False)

    # Company workforce request fields
    workers_needed = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(200)])
    min_experience_years = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(60)])
    start_in_days = models.PositiveSmallIntegerField(null=True, blank=True)
    requested_start_date = models.DateField(null=True, blank=True)
    industrial_requirements = models.TextField(blank=True)

    class Meta:
        db_table = "jobs_job"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["status", "category", "city"]),
            models.Index(fields=["owner", "status"]),
            models.Index(fields=["creator_type", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} [{self.status}]"


class JobImage(TimeStampedUUIDModel):
    """Photo attached to a job post."""

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="jobs/images/", validators=[validate_image_file])
    caption = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "jobs_job_image"
        ordering = ("sort_order", "created_at")
