"""End-to-end verification tests for OpenAPI schema, rate limiting, and Milestones 1-3 + Admin subcategories."""
from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.categories.models import Subcategory
from apps.common.throttling import AuthRateThrottle


@pytest.mark.django_db
class TestOpenAPIAndEndToEnd:
    def test_openapi_schema_and_docs_endpoints(self, api_client):
        schema = api_client.get("/api/v1/schema/")
        assert schema.status_code == 200
        assert "paths" in schema.data
        assert "/api/v1/auth/register" in schema.data["paths"]
        assert "/api/v1/jobs" in schema.data["paths"]

        docs = api_client.get("/api/v1/docs/")
        assert docs.status_code == 200

    def test_auth_rate_limiting_enforced(self, api_client):
        cache.clear()
        with patch.object(AuthRateThrottle, "get_rate", return_value="2/minute"):
            for _ in range(2):
                resp = api_client.post(
                    "/api/v1/auth/login",
                    {"email": "nobody@example.com", "password": "wrong"},
                    format="json",
                )
                assert resp.status_code == 401
            throttled = api_client.post(
                "/api/v1/auth/login",
                {"email": "nobody@example.com", "password": "wrong"},
                format="json",
            )
            assert throttled.status_code == 429
            assert throttled.json()["error"]["code"] == "throttled"

    def test_admin_subcategory_and_company_request_docs(
        self, auth_client, main_admin_user, company2_user, make_pdf_file
    ):
        main = auth_client(main_admin_user)
        comp = auth_client(company2_user)

        # Subcategory listing and Arabic display name update
        subs = main.get("/api/v1/admin/subcategories")
        assert subs.status_code == 200
        heater = Subcategory.objects.get(slug="heater")
        upd = main.patch(
            f"/api/v1/admin/subcategories/{heater.id}",
            {"name_ar": "سخانات مياه"},
            format="json",
        )
        assert upd.status_code == 200
        assert upd.json()["name_ar"] == "سخانات مياه"

        # Company verification request-documents action
        ver_id = comp.post(
            "/api/v1/company-verifications",
            {
                "business_registration_number": "CR-2026-01",
                "commercial_register": make_pdf_file("cr.pdf"),
                "tax_card": make_pdf_file("tax.pdf"),
            },
            format="multipart",
        ).json()["id"]
        req_docs = main.post(
            f"/api/v1/admin/company-verifications/{ver_id}/request-documents",
            {"notes": "يرجى إرفاق صورة أوضح للسجل التجاري"},
            format="json",
        )
        assert req_docs.status_code == 200
        assert req_docs.json()["status"] == "needs_more_documents"

    def test_milestones_1_2_3_full_customer_craftsman_flow(self, api_client, make_image_file):
        # 1. Register customer & craftsman
        cust_reg = api_client.post(
            "/api/v1/auth/register",
            {
                "email": "e2e_cust@example.com",
                "password": "StrongPassword!123",
                "role": "customer",
                "full_name": "يوسف عادل",
                "phone": "01033445566",
            },
            format="json",
        )
        assert cust_reg.status_code == 201
        cust_token = cust_reg.json()["tokens"]["access"]

        craft_reg = api_client.post(
            "/api/v1/auth/register",
            {
                "email": "e2e_craft@example.com",
                "password": "StrongPassword!123",
                "role": "craftsman",
                "full_name": "حسن الكهربائي",
                "phone": "01077889900",
            },
            format="json",
        )
        assert craft_reg.status_code == 201
        craft_token = craft_reg.json()["tokens"]["access"]

        # 2. Craftsman completes profile, adds service area & portfolio
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {craft_token}")
        prof = api_client.patch(
            "/api/v1/profiles/me",
            {
                "subcategory_slug": "wiring",
                "experience_years": 7,
                "headline": "كهربائي تأسيس وصيانة",
                "bio": "خبرة 7 سنوات في تمديدات الشقق",
                "available_now": True,
            },
            format="json",
        )
        assert prof.status_code == 200
        craftsman_id = prof.json()["id"]

        area = api_client.post(
            "/api/v1/craftsmen/me/service-areas",
            {"city": "القاهرة", "district": "الزمالك", "radius_km": 25},
            format="json",
        )
        assert area.status_code == 201

        port = api_client.post(
            "/api/v1/craftsmen/me/portfolio",
            {"title": "تأسيس كهرباء شقة", "images": [make_image_file("work.jpg")]},
            format="multipart",
        )
        assert port.status_code == 201

        # Public discovery finds the new craftsman
        disc = api_client.get("/api/v1/craftsmen?category=electricity&city=القاهرة")
        assert disc.status_code == 200
        assert any(r["id"] == craftsman_id for r in disc.json()["results"])

        # 3. Customer posts job (with mocked AI), gets matches, accepts quote, completes booking
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {cust_token}")
        ai_cls = {
            "category": "electricity",
            "category_name_ar": "كهرباء",
            "subcategory": "wiring",
            "confidence": 0.92,
            "needs_clarification": False,
            "alternatives": [],
            "missing_details": [],
            "extracted": {"city": "القاهرة", "urgency": 1, "size_level": 1},
            "follow_up_questions_ar": [],
        }
        with patch("apps.jobs.services.classify_job_text", return_value=ai_cls):
            job = api_client.post(
                "/api/v1/jobs",
                {
                    "title": "مشكلة سلك كهرباء",
                    "description": "في قفلة في فيشة المطبخ",
                    "city": "القاهرة",
                },
                format="json",
            )
        assert job.status_code == 201
        job_id = job.json()["id"]

        with patch(
            "apps.matching.services.match_job_candidates",
            return_value={
                "ranking": [
                    {"rank": 1, "craftsman_id": craftsman_id, "score": 2.4, "distance_km": 1.0, "reasons_ar": ["قريب منك"]}
                ]
            },
        ):
            matches = api_client.get(f"/api/v1/jobs/{job_id}/matches")
        assert matches.status_code == 200
        assert matches.json()["ranking"][0]["craftsman_id"] == craftsman_id

        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {craft_token}")
        quote = api_client.post(
            f"/api/v1/jobs/{job_id}/quotes",
            {"proposed_price_egp": "350.00", "description": "جاهز النهاردة"},
            format="json",
        )
        assert quote.status_code == 201
        quote_id = quote.json()["id"]

        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {cust_token}")
        accepted = api_client.post(f"/api/v1/quotes/{quote_id}/accept", {"scheduled_date": "2026-12-15"}, format="json")
        assert accepted.status_code == 200
        booking_id = accepted.json()["booking"]["id"]

        done = api_client.post(f"/api/v1/bookings/{booking_id}/complete")
        assert done.status_code == 200
        assert done.json()["status"] == "completed"
