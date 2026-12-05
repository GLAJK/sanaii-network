"""Flask REST service exposing every AI module to the Sanai'i back-end (JSON in / JSON out).

Run:   python -m sanaii_ai.api            (dev server on :8000)
Prod:  gunicorn -w 2 -b 0.0.0.0:8000 "sanaii_ai.api:create_app()"
Env :  SANAII_API_KEY (if set, every request must send header X-API-Key)
       SANAII_ID_SALT (salt for hashed national IDs), ANTHROPIC_API_KEY (optional LLM polishing)
"""
import json
import os
from functools import lru_cache

from flask import Flask, jsonify, request

from .config import CITIES, MODEL_DIR, SUB_TO_CAT, CATEGORIES
from .id_verify import DuplicateRegistry, TrustScorer, parse_national_id, verify_application
from .job_classifier import JobClassifier, extract_job_features
from .matching import (COMPANY_MODEL_PATH, JOB_MODEL_PATH, Ranker, rank_for_company, rank_for_job)
from .price import PriceEstimator
from .profile_assistant import generate_profile
from .reviews import ReviewAnalyzer, summarize_reviews


@lru_cache(maxsize=None)
def _models():
    need = [JOB_MODEL_PATH, COMPANY_MODEL_PATH, MODEL_DIR / "job_classifier.joblib", MODEL_DIR / "price_model.joblib",
            MODEL_DIR / "review_model.joblib", MODEL_DIR / "trust_model.joblib"]
    if any(not p.exists() for p in need):
        raise RuntimeError("Models not found - run `python -m sanaii_ai.train_all` first.")
    return {"classifier": JobClassifier.load(), "job_ranker": Ranker.load(JOB_MODEL_PATH),
            "company_ranker": Ranker.load(COMPANY_MODEL_PATH), "price": PriceEstimator.load(),
            "reviews": ReviewAnalyzer.load(), "trust": TrustScorer.load(),
            "registry": DuplicateRegistry(os.environ.get("SANAII_REGISTRY_PATH", str(MODEL_DIR / "registry.json")))}


class ApiError(Exception):
    def __init__(self, msg, code=400):
        self.msg, self.code = msg, code


def _need(d: dict, *keys):
    miss = [k for k in keys if d.get(k) in (None, "")]
    if miss:
        raise ApiError(f"missing field(s): {', '.join(miss)}")


def _fill_location(d: dict, what="job"):
    if d.get("lat") is None or d.get("lon") is None:
        if d.get("city") in CITIES:
            d["lat"], d["lon"] = CITIES[d["city"]][:2]
        else:
            raise ApiError(f"{what}: provide lat/lon or a known city ({', '.join(CITIES)})")


def check_production_config() -> None:
    """With SANAII_ENV=production the service refuses to start on missing or default secrets
    (an open API or a guessable ID salt must never reach a real deployment)."""
    if os.environ.get("SANAII_ENV", "dev").strip().lower() != "production":
        return
    weak = [name for name in ("SANAII_API_KEY", "SANAII_ID_SALT")
            if not os.environ.get(name) or os.environ[name].startswith(("change-me", "dev-"))]
    if weak:
        raise RuntimeError("Refusing to start with SANAII_ENV=production: set strong, non-default values for " + ", ".join(weak))


def create_app() -> Flask:
    check_production_config()
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
    app.json.ensure_ascii = False

    @app.before_request
    def _auth():
        key = os.environ.get("SANAII_API_KEY")
        if key and request.path != "/health" and request.headers.get("X-API-Key") != key:
            return jsonify(error="unauthorized"), 401

    @app.errorhandler(ApiError)
    def _api_error(e):
        return jsonify(error=e.msg), e.code

    @app.errorhandler(413)
    def _too_big(_):
        return jsonify(error="file too large (max 8 MB)"), 413

    @app.errorhandler(Exception)
    def _unexpected(e):
        # Log only the exception class name; never log request bodies or exception messages that may contain national IDs.
        app.logger.error("unhandled error: %s", type(e).__name__)
        return jsonify(error="internal error", detail=type(e).__name__), 500

    def body() -> dict:
        d = request.get_json(silent=True)
        if not isinstance(d, dict):
            raise ApiError("request body must be a JSON object")
        return d

    @app.get("/health")
    def health():
        try:
            _models()
            return jsonify(status="ok", categories=list(CATEGORIES), cities=list(CITIES))
        except RuntimeError as e:
            return jsonify(status="models_missing", detail=str(e)), 503

    @app.post("/classify-job")
    def classify_job():
        d = body(); _need(d, "text")
        return jsonify(_models()["classifier"].analyze(d["text"]))

    @app.post("/match")
    def match():
        d = body(); _need(d, "job", "candidates")
        job = dict(d["job"])
        if not job.get("category"):                                   # allow raw text instead of a category
            _need(job, "text")
            a = _models()["classifier"].analyze(job["text"])
            if not a["category"]:
                raise ApiError("could not infer the trade from the text; ask the customer to clarify", 422)
            job["category"], job["subcategory"] = a["category"], a["subcategory"]
            job.update({k: v for k, v in a["extracted"].items() if k == "urgency" and "urgency" not in job})
            job.setdefault("city", a["extracted"]["city"])
        elif job.get("subcategory") and SUB_TO_CAT.get(job["subcategory"]) != job["category"]:
            raise ApiError("subcategory does not belong to category")
        _fill_location(job)
        return jsonify(job={k: job[k] for k in ("category", "subcategory") if k in job},
                       ranking=rank_for_job(_models()["job_ranker"], job, d["candidates"], int(d.get("top_n", 10)),
                                            d.get("max_distance_km", 60)))

    @app.post("/match-company")
    def match_company():
        d = body(); _need(d, "request", "candidates")
        req = dict(d["request"]); _need(req, "category", "workers_needed"); _fill_location(req, "request")
        return jsonify(rank_for_company(_models()["company_ranker"], req, d["candidates"], int(d.get("top_n", 20))))

    @app.post("/estimate-price")
    def estimate_price():
        d = body()
        sub, extracted = d.get("subcategory"), {}
        if not sub:
            _need(d, "text")
            a = _models()["classifier"].analyze(d["text"])
            if not a["subcategory"]:
                raise ApiError("could not infer the job type from the text", 422)
            sub, extracted = a["subcategory"], a["extracted"]
        if sub not in SUB_TO_CAT:
            raise ApiError(f"unknown subcategory: {sub}")
        g = lambda k, dflt: d.get(k, extracted.get(k, dflt))
        est = _models()["price"].estimate(sub, g("city", None), int(g("urgency", 1)), int(g("size_level", 1)),
                                          int(d.get("materials_included", 0)), float(d.get("craftsman_rating", 4.2)),
                                          int(d.get("craftsman_experience", 5)))
        return jsonify(subcategory=sub, **est)

    @app.post("/analyze-review")
    def analyze_review():
        d = body(); _need(d, "text")
        keys = ("rating", "account_age_days", "reviews_last_24h", "minutes_since_job", "existing_reviews")
        return jsonify(_models()["reviews"].analyze(d["text"], **{k: d[k] for k in keys if k in d}))

    @app.post("/summarize-reviews")
    def summarize():
        d = body(); _need(d, "reviews")
        return jsonify(summarize_reviews(d["reviews"], _models()["reviews"]))

    @app.post("/profile-assistant")
    def profile_assistant():
        d = body(); _need(d, "profile")
        return jsonify(generate_profile(d["profile"], use_llm=bool(d.get("use_llm", False))))

    @app.post("/validate-national-id")
    def validate_id():
        d = body(); _need(d, "national_id")
        r = parse_national_id(d["national_id"])
        r.pop("serial", None)
        r.pop("national_id", None)
        return jsonify(r)

    @app.post("/verify-id")
    def verify_id():
        """multipart/form-data: `form` = JSON string of applicant fields, `id_image` = file (optional), `application_id`, `commit`."""
        if request.content_type and request.content_type.startswith("multipart/"):
            try:
                form = json.loads(request.form.get("form", "{}"))
            except (json.JSONDecodeError, TypeError):
                raise ApiError("form field must be valid JSON")
            if not isinstance(form, dict):
                raise ApiError("form field must be a JSON object")
            f = request.files.get("id_image")
            image = f.read() if f else None
            app_id, commit = request.form.get("application_id"), request.form.get("commit", "false") == "true"
        else:
            d = body(); form, image, app_id, commit = d.get("form", d), None, d.get("application_id"), bool(d.get("commit"))
        _need(form, "national_id", "full_name")
        m = _models()
        res = verify_application(form, image, m["trust"], m["registry"], ignore_application_id=app_id)
        if commit and app_id and res["parsed_id"]["valid"]:
            m["registry"].add(app_id, res["parsed_id"]["national_id"], form.get("full_name", ""),
                              res["parsed_id"].get("birth_date"), form.get("phone"))
        res["parsed_id"].pop("national_id", None)                       # do not echo the full ID back
        res["ocr"].pop("candidates", None)
        res["ocr"].pop("national_id", None)
        return jsonify(res)

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
