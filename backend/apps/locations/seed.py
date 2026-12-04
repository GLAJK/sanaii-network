"""Seed data for the 9 AI-supported Egyptian cities."""
from decimal import Decimal

from django.db import transaction

from .models import SupportedCity

AI_SUPPORTED_CITIES = {
    "القاهرة": ("Cairo", Decimal("30.044400"), Decimal("31.235700")),
    "الجيزة": ("Giza", Decimal("30.013100"), Decimal("31.208900")),
    "6 اكتوبر": ("6th of October", Decimal("29.928500"), Decimal("30.918800")),
    "الاسكندرية": ("Alexandria", Decimal("31.200100"), Decimal("29.918700")),
    "المنصورة": ("Mansoura", Decimal("31.040900"), Decimal("31.378500")),
    "طنطا": ("Tanta", Decimal("30.786500"), Decimal("31.000400")),
    "الزقازيق": ("Zagazig", Decimal("30.587700"), Decimal("31.502000")),
    "اسيوط": ("Assiut", Decimal("27.180900"), Decimal("31.183700")),
    "اسوان": ("Aswan", Decimal("24.088900"), Decimal("32.899800")),
}


@transaction.atomic
def seed_cities() -> None:
    for name_ar, (name_en, lat, lon) in AI_SUPPORTED_CITIES.items():
        SupportedCity.objects.update_or_create(
            name_ar=name_ar,
            defaults={
                "name_en": name_en,
                "latitude": lat,
                "longitude": lon,
                "is_active": True,
            },
        )
