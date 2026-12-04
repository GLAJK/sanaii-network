from rest_framework import serializers

from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    reviewer_id = serializers.UUIDField(source="reviewer.id", read_only=True)
    craftsman_id = serializers.UUIDField(source="craftsman.id", read_only=True)
    booking_id = serializers.UUIDField(source="booking.id", read_only=True)

    class Meta:
        model = Review
        fields = (
            "id",
            "booking_id",
            "reviewer_id",
            "craftsman_id",
            "rating",
            "text",
            "ai_label",
            "ai_suggested_action",
            "ai_reasons",
            "moderation_status",
            "created_at",
        )
        read_only_fields = fields


class ReviewCreateSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    text = serializers.CharField(min_length=2, max_length=3000)
