"""Live integration tests calling the actual Flask AI microservice over HTTP across all endpoints."""
import os
import socket
import subprocess
import time
from pathlib import Path

import httpx
import pytest
from django.conf import settings
from django.test import override_settings

from apps.ai_integration.services import validate_national_id
from apps.bookings.models import Booking, BookingStatus
from apps.categories.models import Category, Subcategory

AI_SERVICE_ROOT = Path(__file__).resolve().parents[2] / "ai-service"
MODELS_READY = (AI_SERVICE_ROOT / "models" / "job_classifier.joblib").is_file()


def _find_ai_python() -> Path | None:
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python"):
        p = AI_SERVICE_ROOT / rel
        if p.is_file():
            return p
    return None


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.skipif(
    not os.environ.get("LIVE_AI_SERVICE_URL") and (not MODELS_READY or _find_ai_python() is None),
    reason="LIVE_AI_SERVICE_URL not set and local AI trained models/venv not available",
)
@pytest.mark.django_db
def test_live_ai_service_contract_integration(
    auth_client, customer_user, craftsman_user, craftsman2_user, company_user, make_image_file
):
    live_url = os.environ.get("LIVE_AI_SERVICE_URL")
    api_key = os.environ.get("AI_SERVICE_API_KEY", settings.AI_SERVICE_API_KEY) if live_url else ""
    proc = None

    if not live_url:
        port = _free_port()
        ai_py = _find_ai_python()
        env = os.environ.copy()
        env["PORT"] = str(port)
        env["SANAII_ID_SALT"] = "integration-test-salt"
        env.pop("SANAII_API_KEY", None)
        proc = subprocess.Popen(
            [str(ai_py), "-m", "sanaii_ai.api"],
            cwd=str(AI_SERVICE_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        live_url = f"http://127.0.0.1:{port}"
        for _ in range(40):
            try:
                r = httpx.get(f"{live_url}/health", timeout=1.0)
                if r.status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.25)
        else:
            proc.terminate()
            pytest.fail("Flask AI service did not become healthy in time.")

    try:
        with override_settings(AI_SERVICE_URL=live_url, AI_SERVICE_API_KEY=api_key):
            client = auth_client(customer_user)

            # 1. Health check sees AI service ok
            health = client.get("/api/v1/health/")
            assert health.status_code == 200
            assert health.json()["ai_service"]["status"] == "ok"

            # 2. Job creation calls real /classify-job
            job_resp = client.post(
                "/api/v1/jobs",
                {
                    "title": "تسريب سخان",
                    "description": "السخان بيسرب مية في الحمام ضروري في القاهرة",
                    "city": "القاهرة",
                },
                format="json",
            )
            assert job_resp.status_code == 201, job_resp.json()
            job_data = job_resp.json()
            assert job_data["category"]["slug"] == "plumbing"
            assert job_data["subcategory"]["slug"] == "heater"

            # 3. Job matching calls real /match
            match_resp = client.get(f"/api/v1/jobs/{job_data['id']}/matches")
            assert match_resp.status_code == 200
            assert len(match_resp.json()["ranking"]) == 1
            assert match_resp.json()["ranking"][0]["craftsman_id"] == str(craftsman_user.craftsman_profile.id)

            # 4. Company team matching calls real /match-company
            comp_client = auth_client(company_user)
            comp_job = comp_client.post(
                "/api/v1/jobs",
                {
                    "title": "فنيين سباكة",
                    "description": "مطلوب فنيين سخانات",
                    "city": "القاهرة",
                    "category_slug": "plumbing",
                    "subcategory_slug": "heater",
                    "workers_needed": 3,
                    "run_ai_classification": False,
                },
                format="json",
            )
            assert comp_job.status_code == 201
            tm = comp_client.post(f"/api/v1/jobs/{comp_job.json()['id']}/team-match")
            assert tm.status_code == 200
            assert len(tm.json()["team"]) == 1
            assert tm.json()["shortfall"] == 2

            # 5. Price estimation calls real /estimate-price
            price_resp = client.post(
                "/api/v1/jobs/estimate-price",
                {"text": "عايز ادهن 4 اوض في القاهرة ضروري"},
                format="json",
            )
            assert price_resp.status_code == 200
            assert price_resp.json()["currency"] == "EGP"
            assert price_resp.json()["informational_only"] is True
            assert price_resp.json()["low"] <= price_resp.json()["median"] <= price_resp.json()["high"]

            # 6. Profile assistant calls real /profile-assistant
            c_client = auth_client(craftsman_user)
            pa_resp = c_client.post("/api/v1/craftsmen/me/profile-assistant", {"use_llm": False}, format="json")
            assert pa_resp.status_code == 200
            assert "سباك" in pa_resp.json()["headline_ar"]

            # 7. Review analysis & summary call real /analyze-review and /summarize-reviews
            from datetime import timedelta
            from django.utils import timezone

            customer_user.date_joined = timezone.now() - timedelta(days=180)
            customer_user.save(update_fields=["date_joined"])
            booking = Booking.objects.create(
                job_id=job_data["id"],
                client=customer_user,
                craftsman=craftsman_user.craftsman_profile,
                status=BookingStatus.COMPLETED,
                completed_at=timezone.now() - timedelta(hours=3),
            )
            rev = client.post(
                f"/api/v1/bookings/{booking.id}/reviews",
                {"rating": 5, "text": "الاسطى شغله نضيف جدا وجه في ميعاده"},
                format="json",
            )
            assert rev.status_code == 201
            assert rev.json()["ai_label"] == "genuine"
            assert rev.json()["moderation_status"] == "published"

            summary = client.get(f"/api/v1/craftsmen/{craftsman_user.craftsman_profile.id}/reviews/summary")
            assert summary.status_code == 200
            assert summary.json()["fallback_mode"] is False
            assert summary.json()["n_used"] == 1

            # 8. National-ID validation (/validate-national-id) & verification (/verify-id with image) never leak full ID
            val_res = validate_national_id("29001010100135")
            assert val_res["valid"] is True
            assert "national_id" not in val_res
            assert "29001010100135" not in str(val_res)

            c2_client = auth_client(craftsman2_user)
            nid = "29001010100135"
            app_resp = c2_client.post(
                "/api/v1/craftsman-applications",
                {
                    "national_id": nid,
                    "full_name": "كريم السباك",
                    "birth_date": "1990-01-01",
                    "gender": "male",
                    "governorate": "القاهرة",
                    "phone": "01055566677",
                    "category_slug": "plumbing",
                    "experience_years": 3,
                    "proof_docs_count": 2,
                    "id_image": make_image_file("id_card.jpg"),
                },
                format="multipart",
            )
            assert app_resp.status_code == 201, app_resp.json()
            assert app_resp.json()["ai_trust_score"] is not None
            assert app_resp.json()["has_id_image"] is True
            assert nid not in str(app_resp.json())
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait(timeout=5)
