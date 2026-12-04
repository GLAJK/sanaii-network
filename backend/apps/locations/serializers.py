from rest_framework import serializers

from .models import Location, SupportedCity


class SupportedCitySerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportedCity
        fields = ("id", "name_ar", "name_en", "latitude", "longitude")


class LocationSerializer(serializers.ModelSerializer):
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)

    class Meta:
        model = Location
        fields = ("id", "city", "district", "address", "latitude", "longitude", "is_ai_supported_city")
        read_only_fields = ("id", "is_ai_supported_city")
