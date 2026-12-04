from decimal import Decimal

from rest_framework import serializers

from apps.categories.serializers import CategorySerializer, SubcategorySerializer

from .models import Job, JobImage, JobStatus


class JobImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobImage
        fields = ("id", "image", "caption", "sort_order", "created_at")
        read_only_fields = ("id", "created_at")


class JobSerializer(serializers.ModelSerializer):
    owner_id = serializers.UUIDField(source="owner.id", read_only=True)
    category = CategorySerializer(read_only=True)
    subcategory = SubcategorySerializer(read_only=True)
    images = JobImageSerializer(many=True, read_only=True)

    class Meta:
        model = Job
        fields = (
            "id",
            "owner_id",
            "creator_type",
            "title",
            "description",
            "category",
            "subcategory",
            "city",
            "district",
            "address",
            "latitude",
            "longitude",
            "urgency",
            "size_level",
            "materials_included",
            "budget_min_egp",
            "budget_max_egp",
            "budget_level",
            "status",
            "ai_status",
            "ai_category",
            "ai_subcategory",
            "ai_confidence",
            "ai_needs_clarification",
            "ai_alternatives",
            "ai_missing_details",
            "ai_follow_up_questions",
            "ai_extracted",
            "ai_classification_overridden",
            "workers_needed",
            "min_experience_years",
            "start_in_days",
            "requested_start_date",
            "industrial_requirements",
            "images",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class JobCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField()
    category_slug = serializers.CharField(required=False, allow_null=True)
    subcategory_slug = serializers.CharField(required=False, allow_null=True)
    city = serializers.CharField(max_length=100)
    district = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    address = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    urgency = serializers.IntegerField(min_value=0, max_value=2, required=False, default=1)
    size_level = serializers.IntegerField(min_value=0, max_value=2, required=False, default=1)
    materials_included = serializers.BooleanField(required=False, default=False)
    budget_min_egp = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )
    budget_max_egp = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )
    budget_level = serializers.DecimalField(
        max_digits=4, decimal_places=2, min_value=Decimal("0.4"), max_value=Decimal("2.0"), required=False, allow_null=True
    )
    status = serializers.ChoiceField(choices=[JobStatus.DRAFT, JobStatus.OPEN], required=False, default=JobStatus.OPEN)
    run_ai_classification = serializers.BooleanField(required=False, default=True)
    workers_needed = serializers.IntegerField(min_value=1, max_value=200, required=False, default=1)
    min_experience_years = serializers.IntegerField(min_value=0, max_value=60, required=False, default=0)
    start_in_days = serializers.IntegerField(min_value=0, max_value=365, required=False, allow_null=True)
    requested_start_date = serializers.DateField(required=False, allow_null=True)
    industrial_requirements = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        b_min = attrs.get("budget_min_egp")
        b_max = attrs.get("budget_max_egp")
        if b_min is not None and b_max is not None and b_min > b_max:
            raise serializers.ValidationError({"budget_max_egp": "budget_max_egp must be >= budget_min_egp."})
        return attrs


class JobUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False)
    category_slug = serializers.CharField(required=False, allow_null=True)
    subcategory_slug = serializers.CharField(required=False, allow_null=True)
    city = serializers.CharField(max_length=100, required=False)
    district = serializers.CharField(max_length=120, required=False, allow_blank=True)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    urgency = serializers.IntegerField(min_value=0, max_value=2, required=False)
    size_level = serializers.IntegerField(min_value=0, max_value=2, required=False)
    materials_included = serializers.BooleanField(required=False)
    budget_min_egp = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )
    budget_max_egp = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
    )
    budget_level = serializers.DecimalField(
        max_digits=4, decimal_places=2, min_value=Decimal("0.4"), max_value=Decimal("2.0"), required=False, allow_null=True
    )
    status = serializers.ChoiceField(choices=JobStatus.choices, required=False)
    workers_needed = serializers.IntegerField(min_value=1, max_value=200, required=False)
    min_experience_years = serializers.IntegerField(min_value=0, max_value=60, required=False)
    start_in_days = serializers.IntegerField(min_value=0, max_value=365, required=False, allow_null=True)
    requested_start_date = serializers.DateField(required=False, allow_null=True)
    industrial_requirements = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        b_min = attrs.get("budget_min_egp")
        b_max = attrs.get("budget_max_egp")
        if b_min is not None and b_max is not None and b_min > b_max:
            raise serializers.ValidationError({"budget_max_egp": "budget_max_egp must be >= budget_min_egp."})
        return attrs


class JobClassifyPreviewSerializer(serializers.Serializer):
    text = serializers.CharField(min_length=3)
