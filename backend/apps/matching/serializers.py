from rest_framework import serializers


class PriceEstimateRequestSerializer(serializers.Serializer):
    text = serializers.CharField(required=False, allow_blank=False)
    subcategory = serializers.CharField(required=False, allow_blank=False)
    city = serializers.CharField(required=False, allow_blank=True)
    urgency = serializers.IntegerField(min_value=0, max_value=2, required=False, default=1)
    size_level = serializers.IntegerField(min_value=0, max_value=2, required=False, default=1)
    materials_included = serializers.IntegerField(min_value=0, max_value=1, required=False, default=0)
    craftsman_rating = serializers.FloatField(min_value=1.0, max_value=5.0, required=False, default=4.2)
    craftsman_experience = serializers.IntegerField(min_value=0, max_value=60, required=False, default=5)

    def validate(self, attrs):
        if not attrs.get("text") and not attrs.get("subcategory"):
            raise serializers.ValidationError("Provide either 'text' or 'subcategory'.")
        return attrs
