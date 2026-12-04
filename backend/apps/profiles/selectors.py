"""Optimized database queries and geographic filtering for craftsman discovery."""
from decimal import Decimal, InvalidOperation

from django.db.models import Prefetch, Q
from rest_framework.exceptions import ValidationError

from apps.common.validators import haversine_km
from apps.portfolios.models import Certificate, CraftsmanSkill, PortfolioImage, PortfolioItem

from .models import CraftsmanProfile, CraftsmanServiceArea


def public_craftsman_queryset():
    return (
        CraftsmanProfile.objects.filter(user__is_active=True, user__is_suspended=False)
        .select_related("user", "category", "subcategory", "home_location")
        .prefetch_related(
            Prefetch("service_areas", queryset=CraftsmanServiceArea.objects.order_by("-is_primary", "city")),
            Prefetch("skills", queryset=CraftsmanSkill.objects.order_by("name")),
            Prefetch("certificates", queryset=Certificate.objects.order_by("-issued_year")),
            Prefetch(
                "portfolio_items",
                queryset=PortfolioItem.objects.prefetch_related(
                    Prefetch("images", queryset=PortfolioImage.objects.order_by("sort_order"))
                ).order_by("-created_at"),
            ),
        )
    )


def _best_area_distance(craftsman: CraftsmanProfile, lat: float, lon: float) -> float | None:
    best: float | None = None
    for area in craftsman.service_areas.all():
        d = haversine_km(lat, lon, float(area.latitude), float(area.longitude))
        if best is None or d < best:
            best = d
    if best is None and craftsman.home_location is not None:
        best = haversine_km(lat, lon, float(craftsman.home_location.latitude), float(craftsman.home_location.longitude))
    return best


def filter_craftsmen(params: dict) -> list[CraftsmanProfile] | object:
    """Filter craftsmen by trade, location, rating, price, verification, availability, experience, skill, and distance."""
    qs = public_craftsman_queryset()

    category = params.get("category")
    if category:
        qs = qs.filter(category__slug=category)

    subcategory = params.get("subcategory")
    if subcategory:
        qs = qs.filter(subcategory__slug=subcategory)

    city = params.get("city")
    if city:
        qs = qs.filter(Q(service_areas__city__iexact=city) | Q(home_location__city__iexact=city)).distinct()

    district = params.get("district")
    if district:
        qs = qs.filter(
            Q(service_areas__district__icontains=district) | Q(home_location__district__icontains=district)
        ).distinct()

    min_rating = params.get("min_rating")
    if min_rating not in (None, ""):
        try:
            qs = qs.filter(average_rating__gte=Decimal(str(min_rating)))
        except InvalidOperation as exc:
            raise ValidationError({"min_rating": "Must be a valid number."}) from exc

    price_min = params.get("price_min")
    if price_min not in (None, ""):
        try:
            qs = qs.filter(price_level__gte=Decimal(str(price_min)))
        except InvalidOperation as exc:
            raise ValidationError({"price_min": "Must be a valid number."}) from exc

    price_max = params.get("price_max")
    if price_max not in (None, ""):
        try:
            qs = qs.filter(price_level__lte=Decimal(str(price_max)))
        except InvalidOperation as exc:
            raise ValidationError({"price_max": "Must be a valid number."}) from exc

    verified = params.get("verified")
    if verified not in (None, ""):
        qs = qs.filter(is_verified=str(verified).lower() in ("true", "1", "yes"))

    available_now = params.get("available_now")
    if available_now not in (None, ""):
        qs = qs.filter(available_now=str(available_now).lower() in ("true", "1", "yes"))

    min_experience = params.get("min_experience")
    if min_experience not in (None, ""):
        try:
            qs = qs.filter(experience_years__gte=int(min_experience))
        except ValueError as exc:
            raise ValidationError({"min_experience": "Must be a valid integer."}) from exc

    skill = params.get("skill")
    if skill:
        qs = qs.filter(skills__name__icontains=skill).distinct()

    search = params.get("q")
    if search:
        qs = qs.filter(
            Q(full_name__icontains=search)
            | Q(headline__icontains=search)
            | Q(bio__icontains=search)
            | Q(skills__name__icontains=search)
        ).distinct()

    ordering = params.get("ordering") or "-average_rating"
    allowed_orderings = {
        "average_rating", "-average_rating",
        "experience_years", "-experience_years",
        "price_level", "-price_level",
        "review_count", "-review_count",
        "created_at", "-created_at",
    }
    if ordering in allowed_orderings:
        qs = qs.order_by(ordering, "-is_verified")
    else:
        qs = qs.order_by("-average_rating", "-is_verified")

    lat_raw, lon_raw = params.get("lat"), params.get("lon")
    max_dist_raw = params.get("max_distance_km")
    if lat_raw not in (None, "") and lon_raw not in (None, ""):
        try:
            lat, lon = float(lat_raw), float(lon_raw)
            max_km = float(max_dist_raw) if max_dist_raw not in (None, "") else 60.0
        except ValueError as exc:
            raise ValidationError({"location": "lat, lon, and max_distance_km must be valid numbers."}) from exc
        if max_km <= 0:
            raise ValidationError({"max_distance_km": "max_distance_km must be positive."})
        matched = []
        for craftsman in qs:
            dist = _best_area_distance(craftsman, lat, lon)
            if dist is not None and dist <= max_km:
                craftsman.computed_distance_km = round(dist, 1)
                matched.append(craftsman)
        if params.get("ordering") == "distance":
            matched.sort(key=lambda c: getattr(c, "computed_distance_km", 9999))
        return matched

    return qs
