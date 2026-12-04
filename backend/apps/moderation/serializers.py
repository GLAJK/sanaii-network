from rest_framework import serializers

from apps.common.validators import validate_document_file

from .models import AbuseReport, ReportTargetType


class AbuseReportSerializer(serializers.ModelSerializer):
    reporter_id = serializers.UUIDField(source="reporter.id", read_only=True)
    trade_category_slug = serializers.CharField(source="trade_category.slug", read_only=True, default=None)

    class Meta:
        model = AbuseReport
        fields = (
            "id",
            "reporter_id",
            "target_type",
            "target_id",
            "trade_category_slug",
            "reason",
            "description",
            "evidence",
            "status",
            "resolution_note",
            "resolved_at",
            "created_at",
        )
        read_only_fields = fields


class AbuseReportCreateSerializer(serializers.Serializer):
    target_type = serializers.ChoiceField(choices=ReportTargetType.choices)
    target_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=120)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    evidence = serializers.FileField(required=False, allow_null=True)

    def validate_evidence(self, value):
        if value is not None:
            validate_document_file(value)
        return value
