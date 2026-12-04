"""Persistent user notification model."""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedUUIDModel


class NotificationEventType(models.TextChoices):
    NEW_QUOTATION = "new_quotation", "New Quotation"
    QUOTE_ACCEPTED = "quote_accepted", "Quotation Accepted"
    QUOTE_REJECTED = "quote_rejected", "Quotation Rejected"
    NEW_JOB_MATCH = "new_job_match", "New Job Match"
    HIRING_REQUEST = "hiring_request", "Hiring Request"
    BOOKING_CONFIRMED = "booking_confirmed", "Booking Confirmed"
    SCHEDULE_CHANGE = "schedule_change", "Schedule Change"
    BOOKING_COMPLETED = "booking_completed", "Booking Completed"
    BOOKING_CANCELLED = "booking_cancelled", "Booking Cancelled"
    NEW_MESSAGE = "new_message", "New Message"
    NEW_REVIEW = "new_review", "New Review"
    APPLICATION_STATUS = "application_status", "Application Status Change"
    MODERATION_DECISION = "moderation_decision", "Moderation Decision"


class Notification(TimeStampedUUIDModel):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    event_type = models.CharField(max_length=40, choices=NotificationEventType.choices, db_index=True)
    title = models.CharField(max_length=200)
    body = models.TextField()
    payload = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notifications_notification"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.event_type} -> {self.recipient_id}"
