"""Matching and price estimation orchestration services."""
from apps.ai_integration.client import AIServiceClientError
from apps.ai_integration.services import estimate_job_price, match_company_candidates, match_job_candidates
from apps.common.exceptions import ExternalServiceError
from apps.common.validators import haversine_km
from apps.jobs.models import Job
from apps.jobs.services import transition_job_status
from apps.jobs.models import JobStatus
from apps.locations.seed import AI_SUPPORTED_CITIES
from apps.profiles.models import CraftsmanProfile
from apps.profiles.selectors import public_craftsman_queryset
from apps.profiles.serializers import CraftsmanPublicSerializer


def _select_candidate_location(craftsman: CraftsmanProfile, job_lat: float, job_lon: float) -> tuple[str, float, float] | None:
    """Pick the service area closest to the job (or home_location fallback)."""
    best: tuple[float, str, float, float] | None = None
    for area in craftsman.service_areas.all():
        a_lat, a_lon = float(area.latitude), float(area.longitude)
        dist = haversine_km(job_lat, job_lon, a_lat, a_lon)
        if best is None or dist < best[0]:
            best = (dist, area.city, a_lat, a_lon)
    if best is not None:
        return best[1], best[2], best[3]
    if craftsman.home_location is not None:
        return (
            craftsman.home_location.city,
            float(craftsman.home_location.latitude),
            float(craftsman.home_location.longitude),
        )
    return None


def _build_job_candidate_record(craftsman: CraftsmanProfile, job_lat: float, job_lon: float) -> dict | None:
    loc = _select_candidate_location(craftsman, job_lat, job_lon)
    if loc is None or craftsman.category is None:
        return None
    city, lat, lon = loc
    return {
        "craftsman_id": str(craftsman.id),
        "category": craftsman.category.slug,
        "subcategory": craftsman.subcategory.slug if craftsman.subcategory else None,
        "city": city,
        "lat": lat,
        "lon": lon,
        "rating": float(craftsman.average_rating) if craftsman.review_count > 0 else 4.0,
        "n_reviews": craftsman.review_count,
        "experience_years": craftsman.experience_years,
        "response_min": craftsman.response_min,
        "available_now": 1 if craftsman.available_now else 0,
        "next_available_days": craftsman.next_available_days,
        "price_level": float(craftsman.price_level),
        "verified": 1 if craftsman.is_verified else 0,
        "completion_rate": float(craftsman.completion_rate),
        "factory_jobs": craftsman.factory_jobs_count,
    }


def find_matches_for_job(*, job: Job, top_n: int = 10, max_distance_km: float | None = 60.0) -> dict:
    """Pre-filter eligible active craftsmen, call AI /match, and enrich with real profiles."""
    qs = public_craftsman_queryset().filter(category__isnull=False)
    if job.category_id:
        qs = qs.filter(category_id=job.category_id)

    job_lat, job_lon = float(job.latitude), float(job.longitude)
    candidates_map: dict[str, CraftsmanProfile] = {}
    ai_candidates: list[dict] = []

    for c in qs:
        rec = _build_job_candidate_record(c, job_lat, job_lon)
        if rec is None:
            continue
        # Respect distance pre-check if max_distance_km is set (AI service also enforces max_distance_km)
        dist = haversine_km(job_lat, job_lon, rec["lat"], rec["lon"])
        if max_distance_km is not None and dist > max_distance_km:
            continue
        candidates_map[rec["craftsman_id"]] = c
        ai_candidates.append(rec)

    if not ai_candidates:
        return {"job_id": str(job.id), "fallback_mode": False, "ranking": []}

    job_payload: dict = {
        "lat": job_lat,
        "lon": job_lon,
        "city": job.city,
        "urgency": job.urgency,
        "budget_level": float(job.budget_level),
    }
    if job.category:
        job_payload["category"] = job.category.slug
        if job.subcategory:
            job_payload["subcategory"] = job.subcategory.slug
    else:
        job_payload["text"] = job.description

    fallback_mode = False
    try:
        ai_res = match_job_candidates(
            job=job_payload,
            candidates=ai_candidates,
            top_n=top_n,
            max_distance_km=max_distance_km,
        )
        raw_ranking = ai_res.get("ranking", [])
    except (ExternalServiceError, AIServiceClientError):
        fallback_mode = True
        # Graceful degradation: sort locally by verified, rating, and distance
        scored = []
        for rec in ai_candidates:
            dist = round(haversine_km(job_lat, job_lon, rec["lat"], rec["lon"]), 1)
            score = (rec["verified"] * 1.0) + (rec["rating"] / 5.0) - (dist / 100.0)
            scored.append({"craftsman_id": rec["craftsman_id"], "score": round(score, 3), "distance_km": dist, "reasons_ar": []})
        scored.sort(key=lambda x: x["score"], reverse=True)
        raw_ranking = [{"rank": idx + 1, **item} for idx, item in enumerate(scored[:top_n])]

    enriched = []
    for item in raw_ranking:
        cid = str(item["craftsman_id"])
        craftsman = candidates_map.get(cid)
        if not craftsman:
            continue
        enriched.append(
            {
                "rank": item.get("rank"),
                "craftsman_id": cid,
                "score": item.get("score"),
                "distance_km": item.get("distance_km"),
                "reasons_ar": item.get("reasons_ar", []),
                "craftsman": CraftsmanPublicSerializer(craftsman).data,
            }
        )

    if job.status == JobStatus.OPEN:
        transition_job_status(job, JobStatus.MATCHING)

    return {"job_id": str(job.id), "fallback_mode": fallback_mode, "ranking": enriched}


def find_company_team_for_job(*, job: Job, top_n: int = 20) -> dict:
    """Pre-filter verified craftsmen for a company workforce request and invoke AI /match-company."""
    if not job.category:
        return {"job_id": str(job.id), "fallback_mode": False, "ranking": [], "team": [], "shortfall": job.workers_needed}

    qs = public_craftsman_queryset().filter(
        is_verified=True,
        category_id=job.category_id,
        experience_years__gte=job.min_experience_years,
    )

    job_lat, job_lon = float(job.latitude), float(job.longitude)
    candidates_map: dict[str, CraftsmanProfile] = {}
    ai_candidates: list[dict] = []

    for c in qs:
        rec = _build_job_candidate_record(c, job_lat, job_lon)
        if rec is None:
            continue
        candidates_map[rec["craftsman_id"]] = c
        ai_candidates.append(rec)

    if not ai_candidates:
        return {
            "job_id": str(job.id),
            "fallback_mode": False,
            "ranking": [],
            "team": [],
            "shortfall": job.workers_needed,
        }

    req_payload = {
        "category": job.category.slug,
        "subcategory": job.subcategory.slug if job.subcategory else None,
        "city": job.city,
        "lat": job_lat,
        "lon": job_lon,
        "workers_needed": job.workers_needed,
        "start_in_days": job.start_in_days if job.start_in_days is not None else 7,
        "min_experience": job.min_experience_years,
    }

    fallback_mode = False
    try:
        ai_res = match_company_candidates(request_data=req_payload, candidates=ai_candidates, top_n=top_n)
        raw_ranking = ai_res.get("ranking", [])
        raw_team = ai_res.get("team", [])
        shortfall = int(ai_res.get("shortfall", max(0, job.workers_needed - len(raw_team))))
    except (ExternalServiceError, AIServiceClientError):
        fallback_mode = True
        scored = []
        for rec in ai_candidates:
            dist = round(haversine_km(job_lat, job_lon, rec["lat"], rec["lon"]), 1)
            score = (rec["rating"] / 5.0) + (min(rec["experience_years"], 15) / 15.0) - (dist / 100.0)
            scored.append({"craftsman_id": rec["craftsman_id"], "score": round(score, 3), "distance_km": dist, "reasons_ar": []})
        scored.sort(key=lambda x: x["score"], reverse=True)
        raw_ranking = [{"rank": idx + 1, **item} for idx, item in enumerate(scored[:top_n])]
        raw_team = [{"craftsman_id": x["craftsman_id"], "score": x["score"]} for x in scored[: job.workers_needed]]
        shortfall = max(0, job.workers_needed - len(raw_team))

    def _enrich_list(items: list[dict]) -> list[dict]:
        out = []
        for item in items:
            cid = str(item["craftsman_id"])
            craftsman = candidates_map.get(cid)
            if not craftsman:
                continue
            out.append({**item, "craftsman_id": cid, "craftsman": CraftsmanPublicSerializer(craftsman).data})
        return out

    if job.status == JobStatus.OPEN:
        transition_job_status(job, JobStatus.MATCHING)

    return {
        "job_id": str(job.id),
        "fallback_mode": fallback_mode,
        "ranking": _enrich_list(raw_ranking),
        "team": _enrich_list(raw_team),
        "shortfall": shortfall,
    }


def estimate_price_for_request(data: dict) -> dict:
    payload = dict(data)
    if payload.get("city") and payload["city"] not in AI_SUPPORTED_CITIES:
        payload["city"] = "القاهرة"
    res = estimate_job_price(payload)
    res["informational_only"] = True
    return res
