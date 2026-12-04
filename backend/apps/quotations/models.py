"""Quotation / offer models for jobs."""
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedUUIDModel


class QuoteStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    ACCEPTED = "accepted", "Accepted"
    REJECTED = "rejected", "Rejected"
    WITHDRAWN = "withdrawn", "Withdrawn"
    EXPIRED = "expired", "Expired"


class Quote(TimeStampedUUIDModel):
    job = models.ForeignKey("jobs.Job", on_delete=models.CASCADE, related_name="quotes")
    craftsman = models.ForeignKey(
        "profiles.CraftsmanProfile",
        on_delete=models.CASCADE,
        related_name="quotes",
    )
    proposed_price_egp = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(1)],
    )
    description = models.TextField()
    estimated_duration_days = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    proposed_availability = models.CharField(max_length=150, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=QuoteStatus.choices,
        default=QuoteStatus.PENDING,
        db_index=True,
    )

    class Meta:
        db_table = "quotations_quote"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["job", "craftsman"],
                condition=Q(status__in=["pending", "accepted"]),
                name="uniq_active_quote_per_craftsman_job",
            ),
        ]
        indexes = [
            models.Index(fields=["job", "status"]),
            models.Index(fields=["craftsman", "status"]),
        ]

    def __str__(self) -> str:
        return f"Quote<{self.craftsman} -> {self.job.title}: {self.proposed_price_egp} EGP>"
