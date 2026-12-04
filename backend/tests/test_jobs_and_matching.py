"""Tests for job creation, AI classification, manual correction, lifecycle, permissions, and matching."""
from unittest.mock import patch

import pytest

from apps.common.exceptions import ExternalServiceError
from apps.jobs.models import Job


@pytest.mark.django_db
class TestJobsAndMatching:
    def test_job_creation_with_ai_classification_and_manual_correction(self, auth_client, customer_user, customer2_user):
        c1 = auth_client(customer_user)
        c2 = auth_client(customer2_user)

        ai_ok = {
            "category": "plumbing",
            "category_name_ar": "سباكة",
            "subcategory": "heater",
            "confidence": 0.96,
            "needs_clarification": False,
            "alternatives": [{"category": "plumbing", "subcategory": "heater", "confidence": 0.96}],
            "missing_details": [],
            "extracted": {"city": "القاهرة", "urgency": 2, "size_level": 1},
            "follow_up_questions_ar": [],
        }
        with patch("apps.jobs.services.classify_job_text", return_value=ai_ok):
            resp = c1.post(
                "/api/v1/jobs",
                {
                    "title": "مشكلة سخان",
                    "description": "السخان بيسرب مية في الحمام ضروري",
                    "city": "القاهرة",
                    "urgency": 2,
                },
                format="json",
            )
        assert resp.status_code == 201
        job_data = resp.json()
        assert job_data["category"]["slug"] == "plumbing"
        assert job_data["subcategory"]["slug"] == "heater"
        assert job_data["ai_classification_overridden"] is False

        # Customer 2 cannot view or modify customer 1's job
        assert c2.get(f"/api/v1/jobs/{job_data['id']}").status_code == 403
        assert c2.patch(f"/api/v1/jobs/{job_data['id']}", {"title": "Hack"}, format="json").status_code == 403

        # Customer 1 manually corrects category -> marks ai_classification_overridden=True
        patch_resp = c1.patch(
            f"/api/v1/jobs/{job_data['id']}",
            {"category_slug": "electricity", "subcategory_slug": "wiring"},
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["category"]["slug"] == "electricity"
        assert patch_resp.json()["ai_classification_overridden"] is True

    def test_uncertain_ai_classification_never_forced(self, auth_client, customer_user):
        client = auth_client(customer_user)
        uncertain = {
            "category": None,
            "category_name_ar": None,
            "subcategory": None,
            "confidence": 0.22,
            "needs_clarification": True,
            "alternatives": [{"category": "plumbing", "subcategory": "leaks", "confidence": 0.22}],
            "missing_details": [{"field": "location", "question_ar": "انت في انهي مدينة؟"}],
            "extracted": {},
            "follow_up_questions_ar": ["ممكن توضحلي المشكلة اكتر؟"],
        }
        with patch("apps.jobs.services.classify_job_text", return_value=uncertain):
            resp = client.post(
                "/api/v1/jobs",
                {"title": "مشكلة عامة", "description": "عايز مساعدة في البيت", "city": "القاهرة"},
                format="json",
            )
        assert resp.status_code == 201
        assert resp.json()["category"] is None
        assert resp.json()["ai_needs_clarification"] is True
        assert len(resp.json()["ai_follow_up_questions"]) == 1

    def test_ai_unavailable_degrades_gracefully_with_manual_category(self, auth_client, customer_user):
        client = auth_client(customer_user)
        with patch("apps.jobs.services.classify_job_text", side_effect=ExternalServiceError("down")):
            # Without manual category -> 400 asking for manual selection
            bad = client.post(
                "/api/v1/jobs",
                {"title": "مشكلة", "description": "حاجة بايظة", "city": "القاهرة"},
                format="json",
            )
            assert bad.status_code == 400

            # With manual category -> succeeds cleanly
            good = client.post(
                "/api/v1/jobs",
                {
                    "title": "مشكلة سباكة",
                    "description": "تسريب مياه",
                    "city": "القاهرة",
                    "category_slug": "plumbing",
                    "subcategory_slug": "leaks",
                },
                format="json",
            )
            assert good.status_code == 201
            assert good.json()["ai_status"] == "manual_fallback"

    def test_non_ai_city_requires_coordinates_and_invalid_transitions_rejected(self, auth_client, customer_user):
        client = auth_client(customer_user)
        # Non-AI city without lat/lon fails
        resp = client.post(
            "/api/v1/jobs",
            {
                "title": "شغل سباكة",
                "description": "تسريب",
                "city": "الغردقة",
                "category_slug": "plumbing",
                "run_ai_classification": False,
            },
            format="json",
        )
        assert resp.status_code == 400

        # Non-AI city with valid Egypt coordinates succeeds
        resp2 = client.post(
            "/api/v1/jobs",
            {
                "title": "شغل سباكة",
                "description": "تسريب",
                "city": "الغردقة",
                "latitude": "27.257900",
                "longitude": "33.811600",
                "category_slug": "plumbing",
                "run_ai_classification": False,
            },
            format="json",
        )
        assert resp2.status_code == 201
        jid = resp2.json()["id"]

        # Close job -> then try to reopen (invalid transition)
        assert client.post(f"/api/v1/jobs/{jid}/close").status_code == 200
        assert client.patch(f"/api/v1/jobs/{jid}", {"status": "open"}, format="json").status_code == 400

    def test_matching_filters_inactive_and_far_craftsmen_and_company_team_match(
        self, auth_client, customer_user, company_user, company2_user, craftsman_user, craftsman2_user
    ):
        cust_client = auth_client(customer_user)
        job_resp = cust_client.post(
            "/api/v1/jobs",
            {
                "title": "تصليح سخان",
                "description": "سخان",
                "city": "القاهرة",
                "category_slug": "plumbing",
                "subcategory_slug": "heater",
                "run_ai_classification": False,
            },
            format="json",
        )
        job_id = job_resp.json()["id"]

        # craftsman1 is in القاهرة (verified); craftsman2 is in اسوان (~680 km -> dropped by 60km filter)
        def fake_match(*, job, candidates, top_n, max_distance_km):
            return {
                "job": job,
                "ranking": [
                    {
                        "rank": idx + 1,
                        "craftsman_id": c["craftsman_id"],
                        "score": 2.1,
                        "distance_km": 2.0,
                        "reasons_ar": ["قريب منك"],
                    }
                    for idx, c in enumerate(candidates)
                ],
            }

        with patch("apps.matching.services.match_job_candidates", side_effect=fake_match):
            m_resp = cust_client.get(f"/api/v1/jobs/{job_id}/matches")
        assert m_resp.status_code == 200
        matched_ids = [r["craftsman_id"] for r in m_resp.json()["ranking"]]
        assert str(craftsman_user.craftsman_profile.id) in matched_ids
        assert str(craftsman2_user.craftsman_profile.id) not in matched_ids

        # Company request isolation & verified-only team matching
        comp1 = auth_client(company_user)
        comp2 = auth_client(company2_user)
        req_resp = comp1.post(
            "/api/v1/jobs",
            {
                "title": "فنيين سباكة للمصنع",
                "description": "نحتاج فنيين صيانة سخانات",
                "city": "القاهرة",
                "category_slug": "plumbing",
                "subcategory_slug": "heater",
                "workers_needed": 3,
                "min_experience_years": 2,
                "start_in_days": 5,
                "run_ai_classification": False,
            },
            format="json",
        )
        assert req_resp.status_code == 201
        req_id = req_resp.json()["id"]

        # Company 2 cannot view or match Company 1's private request
        assert comp2.get(f"/api/v1/jobs/{req_id}").status_code == 403
        assert comp2.post(f"/api/v1/jobs/{req_id}/team-match").status_code == 403

        def fake_comp_match(*, request_data, candidates, top_n):
            assert all(c["verified"] == 1 for c in candidates)
            return {
                "ranking": [{"rank": 1, "craftsman_id": candidates[0]["craftsman_id"], "score": 1.8}],
                "team": [{"craftsman_id": candidates[0]["craftsman_id"], "score": 1.8}],
                "shortfall": max(0, request_data["workers_needed"] - len(candidates)),
            }

        with patch("apps.matching.services.match_company_candidates", side_effect=fake_comp_match):
            tm = comp1.post(f"/api/v1/jobs/{req_id}/team-match")
        assert tm.status_code == 200
        assert len(tm.json()["team"]) == 1
        assert tm.json()["shortfall"] == 2
