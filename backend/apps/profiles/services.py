"""Profile management, server-side metrics, completeness, and AI profile assistant."""
from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User, UserRole
from apps.ai_integration.services import generate_craftsman_profile
from apps.categories.models import Category, Subcategory
from apps.companies.models import CompanyProfile
from apps.locations.services import create_or_update_location, resolve_coordinates

from .models import CraftsmanProfile, CraftsmanServiceArea, CustomerProfile


def recalculate_craftsman_completeness(craftsman: CraftsmanProfile) -> int:
    """Compute profile completeness (0-100) using server-verified relations."""
    score = 0
    if craftsman.full_name.strip():
        score += 10
    if craftsman.subcategory_id:
        score += 15
    elif craftsman.category_id:
        score += 7
    if craftsman.experience_years > 0:
        score += 10

    skills_count = craftsman.skills.count()
    score += 15 if skills_count >= 3 else (7 if skills_count > 0 else 0)

    if craftsman.service_areas.exists():
        score += 10

    photos_count = sum(item.images.count() for item in craftsman.portfolio_items.all())
    score += 20 if photos_count >= 5 else (10 if photos_count > 0 else 0)

    if craftsman.certificates.exists():
        score += 10
    if craftsman.bio.strip():
        score += 10

    score = min(100, score)
    if craftsman.profile_completeness != score:
        craftsman.profile_completeness = score
        craftsman.save(update_fields=["profile_completeness", "updated_at"])
    return score


@transaction.atomic
def update_customer_profile(user: User, data: dict) -> CustomerProfile:
    profile, _ = CustomerProfile.objects.get_or_create(user=user)
    loc_data = data.pop("location", None)
    for field in ("full_name", "phone"):
        if field in data:
            setattr(profile, field, data[field])
    if "photo" in data:
        profile.photo = data["photo"]
    if loc_data:
        profile.location = create_or_update_location(**loc_data, instance=profile.location)
    profile.save()
    return profile


@transaction.atomic
def update_craftsman_profile(user: User, data: dict) -> CraftsmanProfile:
    profile, _ = CraftsmanProfile.objects.get_or_create(user=user)

    cat_slug = data.pop("category_slug", None)
    sub_slug = data.pop("subcategory_slug", None)
    loc_data = data.pop("home_location", None)

    if sub_slug is not None:
        sub = Subcategory.objects.filter(slug=sub_slug, is_active=True).select_related("category").first()
        if not sub:
            raise ValidationError({"subcategory_slug": f"Unknown or inactive subcategory '{sub_slug}'."})
        if cat_slug and sub.category.slug != cat_slug:
            raise ValidationError({"subcategory_slug": "Subcategory does not belong to the specified category."})
        profile.subcategory = sub
        profile.category = sub.category
    elif cat_slug is not None:
        cat = Category.objects.filter(slug=cat_slug, is_active=True).first()
        if not cat:
            raise ValidationError({"category_slug": f"Unknown or inactive category '{cat_slug}'."})
        if profile.subcategory and profile.subcategory.category_id != cat.id:
            profile.subcategory = None
        profile.category = cat

    allowed_fields = (
        "full_name",
        "headline",
        "bio",
        "experience_years",
        "available_now",
        "next_available_days",
        "price_level",
        "photo",
    )
    for field in allowed_fields:
        if field in data:
            setattr(profile, field, data[field])

    if loc_data:
        profile.home_location = create_or_update_location(**loc_data, instance=profile.home_location)

    profile.save()
    recalculate_craftsman_completeness(profile)
    return profile


@transaction.atomic
def update_company_profile(user: User, data: dict) -> CompanyProfile:
    profile, _ = CompanyProfile.objects.get_or_create(user=user)
    loc_data = data.pop("business_location", None)
    allowed_fields = (
        "company_name",
        "logo",
        "description",
        "contact_email",
        "contact_phone",
        "industry_sector",
        "commercial_registration_number",
        "tax_number",
    )
    for field in allowed_fields:
        if field in data:
            setattr(profile, field, data[field])
    if loc_data:
        profile.business_location = create_or_update_location(**loc_data, instance=profile.business_location)
    profile.save()
    return profile


def get_or_init_profile(user: User):
    if user.role == UserRole.CUSTOMER:
        return CustomerProfile.objects.get_or_create(user=user)[0]
    if user.role == UserRole.CRAFTSMAN:
        return CraftsmanProfile.objects.get_or_create(user=user)[0]
    if user.role == UserRole.COMPANY:
        return CompanyProfile.objects.get_or_create(user=user)[0]
    return None


@transaction.atomic
def add_service_area(craftsman: CraftsmanProfile, data: dict) -> CraftsmanServiceArea:
    lat, lon, _ = resolve_coordinates(
        data["city"],
        data.get("latitude"),
        data.get("longitude"),
    )
    is_primary = bool(data.get("is_primary", False))
    if is_primary:
        craftsman.service_areas.update(is_primary=False)
    area = CraftsmanServiceArea.objects.create(
        craftsman=craftsman,
        city=data["city"].strip(),
        district=(data.get("district") or "").strip(),
        address=(data.get("address") or "").strip(),
        latitude=lat,
        longitude=lon,
        radius_km=data.get("radius_km", 15),
        is_primary=is_primary or not craftsman.service_areas.exists(),
    )
    recalculate_craftsman_completeness(craftsman)
    return area


def request_profile_assistant(craftsman: CraftsmanProfile, *, use_llm: bool = False) -> dict:
    """Invoke the AI profile assistant with real database facts (craftsman reviews before publishing)."""
    skills = list(craftsman.skills.values_list("name", flat=True))
    areas = list(craftsman.service_areas.values_list("city", flat=True).distinct())
    if not areas and craftsman.home_location:
        areas = [craftsman.home_location.city]
    photo_names = [str(img.image.name) for item in craftsman.portfolio_items.all() for img in item.images.all()]
    cert_titles = list(craftsman.certificates.values_list("title", flat=True))

    payload = {
        "name": craftsman.full_name,
        "category": craftsman.category.slug if craftsman.category else None,
        "subcategory": craftsman.subcategory.slug if craftsman.subcategory else None,
        "experience_years": craftsman.experience_years,
        "skills": skills,
        "areas": areas,
        "portfolio_photos": photo_names,
        "certificates": cert_titles,
    }
    return generate_craftsman_profile(payload, use_llm=use_llm)
