"""Exact AI taxonomy constants and idempotent database seeding."""
from django.db import transaction

from .models import Category, Subcategory

AI_TAXONOMY = {
    "mechanics": {
        "name_ar": "ميكانيكا",
        "name_en": "Mechanics",
        "sort_order": 1,
        "subs": {
            "engine": ("صيانة موتور", "Engine Maintenance"),
            "brakes": ("فرامل", "Brakes"),
            "car_electric": ("كهرباء سيارات", "Car Electrical"),
            "car_ac": ("تكييف سيارات", "Car A/C"),
        },
    },
    "electricity": {
        "name_ar": "كهرباء",
        "name_en": "Electricity",
        "sort_order": 2,
        "subs": {
            "wiring": ("تمديدات وكابلات", "Wiring & Cables"),
            "lighting": ("إضاءة", "Lighting"),
            "panel": ("لوحات وقواطع", "Panels & Breakers"),
        },
    },
    "plumbing": {
        "name_ar": "سباكة",
        "name_en": "Plumbing",
        "sort_order": 3,
        "subs": {
            "leaks": ("تسريبات", "Leaks"),
            "drainage": ("صرف وتسليك", "Drainage"),
            "heater": ("سخانات", "Water Heaters"),
        },
    },
    "carpentry": {
        "name_ar": "نجارة",
        "name_en": "Carpentry",
        "sort_order": 4,
        "subs": {
            "furniture": ("أثاث ومطابخ", "Furniture & Kitchens"),
            "doors": ("أبواب وشبابيك", "Doors & Windows"),
        },
    },
    "blacksmith": {
        "name_ar": "حدادة",
        "name_en": "Blacksmithing",
        "sort_order": 5,
        "subs": {
            "gates": ("بوابات وأبواب حديد", "Iron Gates & Doors"),
            "railings": ("درابزين وحماية", "Railings & Grilles"),
        },
    },
    "painting": {
        "name_ar": "نقاشة",
        "name_en": "Painting",
        "sort_order": 6,
        "subs": {
            "interior": ("دهان داخلي", "Interior Painting"),
            "exterior": ("دهان واجهات", "Exterior Painting"),
        },
    },
    "factory": {
        "name_ar": "أعمال مصانع",
        "name_en": "Factory & Industrial",
        "sort_order": 7,
        "subs": {
            "welding": ("لحام صناعي", "Industrial Welding"),
            "machine_maint": ("صيانة ماكينات", "Machine Maintenance"),
            "lathe": ("مخارط وتشغيل", "Lathe & Machining"),
        },
    },
}


@transaction.atomic
def seed_categories() -> None:
    """Create or update the baseline AI-supported categories and subcategories."""
    for cat_slug, cfg in AI_TAXONOMY.items():
        cat, _ = Category.objects.update_or_create(
            slug=cat_slug,
            defaults={
                "name_ar": cfg["name_ar"],
                "name_en": cfg["name_en"],
                "sort_order": cfg["sort_order"],
                "is_ai_supported": True,
            },
        )
        for sub_slug, (sub_ar, sub_en) in cfg["subs"].items():
            Subcategory.objects.update_or_create(
                slug=sub_slug,
                defaults={
                    "category": cat,
                    "name_ar": sub_ar,
                    "name_en": sub_en,
                    "is_ai_supported": True,
                },
            )
