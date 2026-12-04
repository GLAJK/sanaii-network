"""Booking and work-engagement scheduling models (no payment processing)."""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedUUIDModel


class BookingStatus(models.TextChoices):
    REQUESTED = "requested", "Requested"
    CONFIRMED = "confirmed", "Confirmed"
    RESCHEDULE_REQUESTED = "reschedule_requested", "Reschedule Requested"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class Booking(TimeStampedUUIDModel):
    """Scheduled engagement between a client (customer or company) and a craftsman."""

    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.CASCADE,
        related_name="bookings",
    )
    quote = models.OneToOneField(
        "quotations.Quote",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="booking",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="client_bookings",
    )
    craftsman = models.ForeignKey(
        "profiles.CraftsmanProfile",
        on_delete=models.CASCADE,
        related_name="bookings",
    )
    status = models.CharField(
        max_length=30,
        choices=BookingStatus.choices,
        default=BookingStatus.REQUESTED,
        db_index=True,
    )
    scheduled_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    reschedule_requested_date = models.DateField(null=True, blank=True)
    reschedule_requested_start_time = models.TimeField(null=True, blank=True)
    reschedule_requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reschedule_requests",
    )
    reschedule_reason = models.TextField(blank=True)

    completion_confirmed_by_client = models.BooleanField(default=False)
    completion_confirmed_by_craftsman = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        db_table = "bookings_booking"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["client", "status"]),
            models.Index(fields=["craftsman", "status"]),
            models.Index(fields=["job", "status"]),
        ]

    def __str__(self) -> str:
        return f"Booking<{self.job.title} -> {self.craftsman} [{self.status}]>"
