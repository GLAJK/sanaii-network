from rest_framework import serializers

from apps.profiles.serializers import CraftsmanPublicSerializer

from .models import Booking


class BookingSerializer(serializers.ModelSerializer):
    job_title = serializers.CharField(source="job.title", read_only=True)
    client_id = serializers.UUIDField(source="client.id", read_only=True)
    craftsman = CraftsmanPublicSerializer(read_only=True)

    class Meta:
        model = Booking
        fields = (
            "id",
            "job_id",
            "job_title",
            "quote_id",
            "client_id",
            "craftsman",
            "status",
            "scheduled_date",
            "start_time",
            "end_time",
            "reschedule_requested_date",
            "reschedule_requested_start_time",
            "reschedule_reason",
            "completion_confirmed_by_client",
            "completion_confirmed_by_craftsman",
            "completed_at",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class BookingCreateSerializer(serializers.Serializer):
    job_id = serializers.UUIDField()
    craftsman_id = serializers.UUIDField()
    scheduled_date = serializers.DateField(required=False, allow_null=True)
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        st, et = attrs.get("start_time"), attrs.get("end_time")
        if st and et and st >= et:
            raise serializers.ValidationError({"end_time": "end_time must be after start_time."})
        return attrs


class BookingUpdateSerializer(serializers.Serializer):
    scheduled_date = serializers.DateField(required=False, allow_null=True)
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        st, et = attrs.get("start_time"), attrs.get("end_time")
        if st and et and st >= et:
            raise serializers.ValidationError({"end_time": "end_time must be after start_time."})
        return attrs


class BookingRescheduleSerializer(serializers.Serializer):
    new_date = serializers.DateField()
    new_start_time = serializers.TimeField(required=False, allow_null=True)
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class BookingCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")
