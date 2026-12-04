"""Typed domain service wrappers over AIClient."""
from .client import ai_client


def classify_job_text(text: str) -> dict:
    return ai_client.post_json("/classify-job", {"text": text}, allow_retry=True)


def match_job_candidates(*, job: dict, candidates: list[dict], top_n: int = 10, max_distance_km: float | None = 60) -> dict:
    payload = {
        "job": job,
        "candidates": candidates,
        "top_n": top_n,
        "max_distance_km": max_distance_km,
    }
    return ai_client.post_json("/match", payload, allow_retry=True)


def match_company_candidates(*, request_data: dict, candidates: list[dict], top_n: int = 20) -> dict:
    payload = {
        "request": request_data,
        "candidates": candidates,
        "top_n": top_n,
    }
    return ai_client.post_json("/match-company", payload, allow_retry=True)


def estimate_job_price(payload: dict) -> dict:
    return ai_client.post_json("/estimate-price", payload, allow_retry=True)


def analyze_review_text(
    *,
    text: str,
    rating: int,
    account_age_days: int,
    reviews_last_24h: int,
    minutes_since_job: int,
    existing_reviews: list[str] | None = None,
) -> dict:
    payload = {
        "text": text,
        "rating": rating,
        "account_age_days": account_age_days,
        "reviews_last_24h": reviews_last_24h,
        "minutes_since_job": minutes_since_job,
        "existing_reviews": existing_reviews or [],
    }
    return ai_client.post_json("/analyze-review", payload, allow_retry=True)


def summarize_craftsman_reviews(reviews: list[dict]) -> dict:
    return ai_client.post_json("/summarize-reviews", {"reviews": reviews}, allow_retry=True)


def generate_craftsman_profile(profile_payload: dict, use_llm: bool = False) -> dict:
    return ai_client.post_json(
        "/profile-assistant",
        {"profile": profile_payload, "use_llm": bool(use_llm)},
        allow_retry=True,
    )


def validate_national_id(national_id: str) -> dict:
    return ai_client.post_json("/validate-national-id", {"national_id": national_id}, allow_retry=False)


def verify_national_id(
    *,
    form_data: dict,
    id_image_bytes: bytes | None = None,
    image_filename: str = "id.jpg",
    application_id: str | None = None,
    commit: bool = False,
) -> dict:
    return ai_client.verify_id(
        form_data=form_data,
        id_image_bytes=id_image_bytes,
        image_filename=image_filename,
        application_id=application_id,
        commit=commit,
    )
