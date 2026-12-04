"""Location validation and coordinate resolution helpers."""
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from .models import Location, SupportedCity
from .seed import AI_SUPPORTED_CITIES


def resolve_coordinates(
    city: str,
    latitude: float | Decimal | None = None,
    longitude: float | Decimal | None = None,
) -> tuple[Decimal, Decimal, bool]:
    """Resolve lat/lon for a city; requires explicit valid coordinates outside AI-supported cities."""
    city_clean = (city or "").strip()
    if not city_clean:
        raise ValidationError({"city": "City is required."})

    supported = SupportedCity.objects.filter(name_ar=city_clean, is_active=True).first()
    is_supported = supported is not None or city_clean in AI_SUPPORTED_CITIES

    if latitude is not None and longitude is not None:
        lat = Decimal(str(latitude))
        lon = Decimal(str(longitude))
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            raise ValidationError({"location": "Latitude/longitude out of valid geographic bounds."})
        # Sanity check for Egypt bounding box roughly (21..32 N, 24..37 E) when non-supported or general
        if not (Decimal("21.0") <= lat <= Decimal("32.5") and Decimal("24.0") <= lon <= Decimal("37.5")):
            raise ValidationError({"location": "Coordinates must be within Egypt geographic bounds."})
        return lat, lon, is_supported

    if supported:
        return supported.latitude, supported.longitude, True
    if city_clean in AI_SUPPORTED_CITIES:
        _, lat, lon = AI_SUPPORTED_CITIES[city_clean]
        return lat, lon, True

    raise ValidationError(
        {
            "location": (
                f"City '{city_clean}' is outside the predefined city dictionary; "
                "valid latitude and longitude must be provided."
            )
        }
    )


def create_or_update_location(
    *,
    city: str,
    district: str = "",
    address: str = "",
    latitude: float | Decimal | None = None,
    longitude: float | Decimal | None = None,
    instance: Location | None = None,
) -> Location:
    lat, lon, is_supported = resolve_coordinates(city, latitude, longitude)
    if instance is None:
        return Location.objects.create(
            city=city.strip(),
            district=(district or "").strip(),
            address=(address or "").strip(),
            latitude=lat,
            longitude=lon,
            is_ai_supported_city=is_supported,
        )
    instance.city = city.strip()
    instance.district = (district or "").strip()
    instance.address = (address or "").strip()
    instance.latitude = lat
    instance.longitude = lon
    instance.is_ai_supported_city = is_supported
    instance.save()
    return instance
