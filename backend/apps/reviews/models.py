"""Review and AI moderation models tied strictly to completed bookings."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedUUIDModel


class ReviewModerationStatus(models.TextChoices):
    PUBLISHED = "published", "Published"
    PENDING_MODERATION = "pending_moderation", "Pending Moderation"
    HIDDEN = "hidden", "Hidden"
    REJECTED = "rejected", "Rejected"


class Review(TimeStampedUUIDModel):
    booking = models.OneToOneField(
        "bookings.Booking",
        on_delete=models.CASCADE,
        related_name="review",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="written_reviews",
    )
    craftsman = models.ForeignKey(
        "profiles.CraftsmanProfile",
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField()

    # AI analysis outputs
    ai_label = models.CharField(max_length=30, default="unknown")
    ai_probabilities = models.JSONField(default=dict, blank=True)
    ai_suggested_action = models.CharField(max_length=40, default="hold_for_moderator")
    ai_reasons = models.JSONField(default=list, blank=True)

    # Human moderation controls
    moderation_status = models.CharField(
        max_length=30,
        choices=ReviewModerationStatus.choices,
        default=ReviewModerationStatus.PENDING_MODERATION,
        db_index=True,
    )
    moderated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderated_reviews",
    )
    moderated_at = models.DateTimeField(null=True, blank=True)
    moderation_note = models.TextField(blank=True)

    class Meta:
        db_table = "reviews_review"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["craftsman", "moderation_status"]),
        ]

    def __str__(self) -> str:
        return f"Review<{self.rating}/5 -> {self.craftsman} [{self.moderation_status}]>"
