"""Job lifecycle state machine, AI classification integration, and CRUD services."""
from datetime import date
from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User, UserRole
from apps.ai_integration.client import AIServiceClientError
from apps.ai_integration.services import classify_job_text
from apps.categories.models import Category, Subcategory
from apps.common.exceptions import ExternalServiceError, InvalidStateTransitionError
from apps.locations.services import resolve_coordinates

from .models import Job, JobCreatorType, JobImage, JobStatus

ALLOWED_JOB_TRANSITIONS: dict[str, set[str]] = {
    JobStatus.DRAFT: {JobStatus.OPEN, JobStatus.CANCELLED},
    JobStatus.OPEN: {JobStatus.MATCHING, JobStatus.IN_PROGRESS, JobStatus.CANCELLED, JobStatus.CLOSED},
    JobStatus.MATCHING: {JobStatus.OPEN, JobStatus.IN_PROGRESS, JobStatus.CANCELLED, JobStatus.CLOSED},
    JobStatus.IN_PROGRESS: {JobStatus.COMPLETED, JobStatus.CANCELLED},
    JobStatus.COMPLETED: {JobStatus.CLOSED},
    JobStatus.CANCELLED: {JobStatus.CLOSED},
    JobStatus.CLOSED: set(),
}

# Illustrative baseline medians (matching ai-service/sanaii_ai/price.py) for normalizing EGP budgets -> budget_level.
_SUB_BASE_EGP = {
    "engine": 600, "brakes": 350, "car_electric": 300, "car_ac": 400,
    "wiring": 800, "lighting": 400, "panel": 500,
    "leaks": 250, "drainage": 250, "heater": 350,
    "furniture": 2500, "doors": 1200,
    "gates": 3500, "railings": 3000,
    "interior": 3000, "exterior": 5000,
    "welding": 2500, "machine_maint": 2000, "lathe": 1500,
}


def compute_budget_level(
    *,
    subcategory_slug: str | None,
    budget_min_egp: Decimal | None,
    budget_max_egp: Decimal | None,
    explicit_budget_level: Decimal | None = None,
) -> Decimal:
    if explicit_budget_level is not None:
        return explicit_budget_level
    ref_egp = budget_max_egp or budget_min_egp
    if ref_egp is None:
        return Decimal("1.00")
    base = Decimal(str(_SUB_BASE_EGP.get(subcategory_slug or "", 1000)))
    ratio = max(Decimal("0.50"), min(Decimal("1.80"), (ref_egp / base).quantize(Decimal("0.01"))))
    return ratio


def resolve_trade_selection(category_slug: str | None, subcategory_slug: str | None) -> tuple[Category | None, Subcategory | None]:
    if subcategory_slug:
        sub = Subcategory.objects.filter(slug=subcategory_slug, is_active=True).select_related("category").first()
        if not sub:
            raise ValidationError({"subcategory_slug": f"Unknown or inactive subcategory '{subcategory_slug}'."})
        if category_slug and sub.category.slug != category_slug:
            raise ValidationError({"subcategory_slug": "Subcategory does not belong to the specified category."})
        return sub.category, sub
    if category_slug:
        cat = Category.objects.filter(slug=category_slug, is_active=True).first()
        if not cat:
            raise ValidationError({"category_slug": f"Unknown or inactive category '{category_slug}'."})
        return cat, None
    return None, None


@transaction.atomic
def transition_job_status(job: Job, new_status: str) -> Job:
    if new_status == job.status:
        return job
    allowed = ALLOWED_JOB_TRANSITIONS.get(job.status, set())
    if new_status not in allowed:
        raise InvalidStateTransitionError(
            f"Cannot transition job from '{job.status}' to '{new_status}'.",
            details={"current_status": job.status, "requested_status": new_status, "allowed": sorted(allowed)},
        )
    job.status = new_status
    job.save(update_fields=["status", "updated_at"])

    if new_status == JobStatus.CANCELLED:
        # Cascade cancellation to non-terminal bookings and pending quotes
        job.bookings.exclude(status__in=["completed", "cancelled"]).update(status="cancelled")
        job.quotes.filter(status="pending").update(status="rejected")

    return job


def _apply_ai_classification(job: Job, description: str, manual_cat: Category | None, manual_sub: Subcategory | None) -> None:
    try:
        ai_res = classify_job_text(description)
    except (ExternalServiceError, AIServiceClientError):
        job.ai_status = "manual_fallback"
        if manual_cat is None:
            raise ValidationError(
                {
                    "category_slug": (
                        "Automatic job classification is temporarily unavailable. "
                        "Please select a trade category manually."
                    )
                }
            )
        return

    job.ai_category = ai_res.get("category") or ""
    job.ai_subcategory = ai_res.get("subcategory") or ""
    job.ai_confidence = ai_res.get("confidence")
    job.ai_needs_clarification = bool(ai_res.get("needs_clarification", False))
    job.ai_alternatives = ai_res.get("alternatives") or []
    job.ai_missing_details = ai_res.get("missing_details") or []
    job.ai_follow_up_questions = ai_res.get("follow_up_questions_ar") or []
    job.ai_extracted = ai_res.get("extracted") or {}

    if manual_cat is not None:
        job.ai_status = "classified" if not job.ai_needs_clarification else "needs_clarification"
        if job.ai_category and manual_cat.slug != job.ai_category:
            job.ai_classification_overridden = True
        return

    if not job.ai_needs_clarification and job.ai_category:
        cat = Category.objects.filter(slug=job.ai_category, is_active=True).first()
        sub = Subcategory.objects.filter(slug=job.ai_subcategory, is_active=True).first() if job.ai_subcategory else None
        job.category = cat
        job.subcategory = sub
        job.ai_status = "classified"
    else:
        # Never force an uncertain AI classification
        job.ai_status = "needs_clarification"


@transaction.atomic
def create_job(*, owner: User, data: dict) -> Job:
    if owner.role == UserRole.CUSTOMER:
        creator_type = JobCreatorType.CUSTOMER
    elif owner.role == UserRole.COMPANY:
        creator_type = JobCreatorType.COMPANY
    else:
        raise PermissionDenied("Only customers and companies can post jobs.")

    data = dict(data)
    cat_slug = data.pop("category_slug", None)
    sub_slug = data.pop("subcategory_slug", None)
    run_ai = data.pop("run_ai_classification", True)
    explicit_budget_level = data.pop("budget_level", None)

    manual_cat, manual_sub = resolve_trade_selection(cat_slug, sub_slug)
    lat, lon, _ = resolve_coordinates(data["city"], data.get("latitude"), data.get("longitude"))

    initial_status = data.pop("status", JobStatus.OPEN)
    if initial_status not in (JobStatus.DRAFT, JobStatus.OPEN):
        raise ValidationError({"status": "Jobs may only be created in 'draft' or 'open' status."})

    if creator_type == JobCreatorType.CUSTOMER and data.get("workers_needed", 1) > 1:
        raise ValidationError({"workers_needed": "Multi-worker requests are reserved for company accounts."})

    start_in_days = data.get("start_in_days")
    if start_in_days is None and data.get("requested_start_date"):
        delta = (data["requested_start_date"] - date.today()).days
        start_in_days = max(0, delta)

    job = Job(
        owner=owner,
        creator_type=creator_type,
        title=data["title"].strip(),
        description=data["description"].strip(),
        category=manual_cat,
        subcategory=manual_sub,
        city=data["city"].strip(),
        district=(data.get("district") or "").strip(),
        address=(data.get("address") or "").strip(),
        latitude=lat,
        longitude=lon,
        urgency=data.get("urgency", 1),
        size_level=data.get("size_level", 1),
        materials_included=data.get("materials_included", False),
        budget_min_egp=data.get("budget_min_egp"),
        budget_max_egp=data.get("budget_max_egp"),
        status=initial_status,
        workers_needed=data.get("workers_needed", 1),
        min_experience_years=data.get("min_experience_years", 0),
        start_in_days=start_in_days,
        requested_start_date=data.get("requested_start_date"),
        industrial_requirements=(data.get("industrial_requirements") or "").strip(),
    )

    if run_ai:
        _apply_ai_classification(job, job.description, manual_cat, manual_sub)

    sub_slug_final = job.subcategory.slug if job.subcategory else None
    job.budget_level = compute_budget_level(
        subcategory_slug=sub_slug_final,
        budget_min_egp=job.budget_min_egp,
        budget_max_egp=job.budget_max_egp,
        explicit_budget_level=explicit_budget_level,
    )
    job.save()
    return job


@transaction.atomic
def update_job(*, job: Job, actor: User, data: dict) -> Job:
    if job.owner_id != actor.id:
        raise PermissionDenied("Only the job owner can modify this job.")
    if job.status in (JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.CLOSED):
        raise InvalidStateTransitionError(f"Cannot edit a job in '{job.status}' status.")

    data = dict(data)
    if "category_slug" in data or "subcategory_slug" in data:
        cat_slug = data.pop("category_slug", job.category.slug if job.category else None)
        sub_slug = data.pop("subcategory_slug", None)
        cat, sub = resolve_trade_selection(cat_slug, sub_slug)
        job.category = cat
        job.subcategory = sub
        if job.ai_category and cat and cat.slug != job.ai_category:
            job.ai_classification_overridden = True

    if "city" in data or "latitude" in data or "longitude" in data:
        city = data.get("city", job.city)
        lat_arg = data.get("latitude", job.latitude if "city" not in data else None)
        lon_arg = data.get("longitude", job.longitude if "city" not in data else None)
        lat, lon, _ = resolve_coordinates(city, lat_arg, lon_arg)
        job.city = city.strip()
        job.latitude = lat
        job.longitude = lon

    new_status = data.pop("status", None)
    if "workers_needed" in data:
        new_workers = data["workers_needed"]
        if job.creator_type == JobCreatorType.CUSTOMER and new_workers > 1:
            raise ValidationError({"workers_needed": "Multi-worker requests are reserved for company accounts."})
        active_bookings_count = job.bookings.exclude(status="cancelled").count()
        if new_workers < active_bookings_count:
            raise ValidationError(
                {
                    "workers_needed": (
                        f"Cannot reduce workers_needed ({new_workers}) below active bookings ({active_bookings_count})."
                    )
                }
            )
    for field in (
        "title",
        "description",
        "district",
        "address",
        "urgency",
        "size_level",
        "materials_included",
        "budget_min_egp",
        "budget_max_egp",
        "workers_needed",
        "min_experience_years",
        "start_in_days",
        "requested_start_date",
        "industrial_requirements",
    ):
        if field in data:
            setattr(job, field, data[field])

    job.budget_level = compute_budget_level(
        subcategory_slug=job.subcategory.slug if job.subcategory else None,
        budget_min_egp=job.budget_min_egp,
        budget_max_egp=job.budget_max_egp,
        explicit_budget_level=data.get("budget_level"),
    )
    job.save()

    if new_status:
        transition_job_status(job, new_status)

    return job


def add_job_images(*, job: Job, actor: User, files: list) -> list[JobImage]:
    if job.owner_id != actor.id:
        raise PermissionDenied("Only the job owner can upload images to this job.")
    created = []
    base = job.images.count()
    for idx, f in enumerate(files):
        created.append(JobImage.objects.create(job=job, image=f, sort_order=base + idx))
    return created
