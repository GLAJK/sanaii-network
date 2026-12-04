from decimal import Decimal

from rest_framework import serializers

from apps.profiles.serializers import CraftsmanPublicSerializer

from .models import Quote


class QuoteSerializer(serializers.ModelSerializer):
    job_id = serializers.UUIDField(source="job.id", read_only=True)
    job_title = serializers.CharField(source="job.title", read_only=True)
    craftsman = CraftsmanPublicSerializer(read_only=True)
    booking_id = serializers.SerializerMethodField()

    class Meta:
        model = Quote
        fields = (
            "id",
            "job_id",
            "job_title",
            "craftsman",
            "proposed_price_egp",
            "description",
            "estimated_duration_days",
            "proposed_availability",
            "expires_at",
            "status",
            "booking_id",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_booking_id(self, obj: Quote) -> str | None:
        booking = getattr(obj, "booking", None)
        return str(booking.id) if booking else None


class QuoteCreateSerializer(serializers.Serializer):
    proposed_price_egp = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("1"))
    description = serializers.CharField(min_length=3)
    estimated_duration_days = serializers.IntegerField(min_value=1, max_value=365, required=False, default=1)
    proposed_availability = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    expires_at = serializers.DateTimeField(required=False, allow_null=True)


class QuoteAcceptSerializer(serializers.Serializer):
    scheduled_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
