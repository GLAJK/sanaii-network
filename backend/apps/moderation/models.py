"""Abuse reporting and moderation queue models."""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedUUIDModel
from apps.common.validators import validate_document_file


class ReportTargetType(models.TextChoices):
    USER = "user", "User"
    CRAFTSMAN = "craftsman", "Craftsman Profile"
    COMPANY = "company", "Company Profile"
    JOB = "job", "Job Post"
    REVIEW = "review", "Review"
    MESSAGE = "message", "Message"


class ReportStatus(models.TextChoices):
    OPEN = "open", "Open"
    UNDER_REVIEW = "under_review", "Under Review"
    RESOLVED = "resolved", "Resolved"
    DISMISSED = "dismissed", "Dismissed"


class AbuseReport(TimeStampedUUIDModel):
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submitted_reports",
    )
    target_type = models.CharField(max_length=20, choices=ReportTargetType.choices, db_index=True)
    target_id = models.UUIDField(db_index=True)
    trade_category = models.ForeignKey(
        "categories.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="abuse_reports",
    )
    reason = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    evidence = models.FileField(
        upload_to="moderation/evidence/",
        validators=[validate_document_file],
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=20,
        choices=ReportStatus.choices,
        default=ReportStatus.OPEN,
        db_index=True,
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_reports",
    )
    resolution_note = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "moderation_abuse_report"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["status", "trade_category"]),
            models.Index(fields=["target_type", "target_id"]),
        ]

    def __str__(self) -> str:
        return f"Report<{self.target_type}:{self.target_id} [{self.status}]>"
