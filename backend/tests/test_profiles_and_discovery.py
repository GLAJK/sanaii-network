"""Tests for profiles, mass-assignment protection, portfolios, service areas, discovery, and AI profile assistant."""
from unittest.mock import patch

import pytest


@pytest.mark.django_db
class TestProfilesAndDiscovery:
    def test_mass_assignment_cannot_spoof_verification_or_ratings(self, auth_client, craftsman2_user, company2_user):
        c_client = auth_client(craftsman2_user)
        resp = c_client.patch(
            "/api/v1/profiles/me",
            {
                "full_name": "Updated Name",
                "is_verified": True,
                "average_rating": 5.0,
                "review_count": 999,
                "completion_rate": 1.0,
            },
            format="json",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["full_name"] == "Updated Name"
        assert data["is_verified"] is False
        assert float(data["average_rating"]) == 0.0
        assert data["review_count"] == 0

        comp_client = auth_client(company2_user)
        resp2 = comp_client.patch(
            "/api/v1/profiles/me",
            {"company_name": "Real Co", "is_verified": True},
            format="json",
        )
        assert resp2.status_code == 200
        assert resp2.json()["is_verified"] is False

    def test_portfolio_crud_multi_photo_and_ownership(
        self, auth_client, craftsman_user, craftsman2_user, make_image_file
    ):
        c1 = auth_client(craftsman_user)
        c2 = auth_client(craftsman2_user)

        create_resp = c1.post(
            "/api/v1/craftsmen/me/portfolio",
            {"title": "تركيب سخان غاز", "description": "عمل نظيف", "subcategory_slug": "heater"},
            format="json",
        )
        assert create_resp.status_code == 201
        item_id = create_resp.json()["id"]

        upload_resp = c1.post(
            f"/api/v1/craftsmen/me/portfolio/{item_id}/images",
            {"images": [make_image_file("p1.jpg"), make_image_file("p2.jpg")]},
            format="multipart",
        )
        assert upload_resp.status_code == 201
        assert len(upload_resp.json()["images"]) == 2

        # Craftsman 2 cannot view/modify/delete craftsman 1's private portfolio management routes
        assert c2.patch(f"/api/v1/craftsmen/me/portfolio/{item_id}", {"title": "Hijack"}, format="json").status_code == 404
        assert c2.delete(f"/api/v1/craftsmen/me/portfolio/{item_id}").status_code == 404

    def test_service_areas_and_discovery_filters_and_map(self, api_client, craftsman_user, craftsman2_user):
        # craftsman1 serves القاهرة (verified, heater); craftsman2 serves اسوان (unverified, leaks)
        r_cairo = api_client.get("/api/v1/craftsmen?category=plumbing&city=القاهرة&verified=true")
        assert r_cairo.status_code == 200
        ids = [c["id"] for c in r_cairo.json()["results"]]
        assert str(craftsman_user.craftsman_profile.id) in ids
        assert str(craftsman2_user.craftsman_profile.id) not in ids

        # Distance filter around Cairo excludes Aswan craftsman (~680km away)
        r_dist = api_client.get("/api/v1/craftsmen?lat=30.0444&lon=31.2357&max_distance_km=60")
        assert r_dist.status_code == 200
        dist_ids = [c["id"] for c in r_dist.json()["results"]]
        assert str(craftsman_user.craftsman_profile.id) in dist_ids
        assert str(craftsman2_user.craftsman_profile.id) not in dist_ids

        # Map endpoint provides usable coordinates
        r_map = api_client.get("/api/v1/craftsmen/map?category=plumbing")
        assert r_map.status_code == 200
        assert len(r_map.json()["results"]) >= 2
        assert "latitude" in r_map.json()["results"][0]
        assert "longitude" in r_map.json()["results"][0]

    def test_profile_assistant_integration(self, auth_client, craftsman_user):
        client = auth_client(craftsman_user)
        mocked = {
            "headline_ar": "سباك متخصص في سخانات | خبرة 8 سنين",
            "bio_ar": "انا محمود السباك، سباك متخصص في سخانات وخبرة 8 سنين.",
            "bio_source": "template",
            "suggested_skills_ar": ["تركيب سخانات غاز وكهرباء"],
            "completeness": 65,
            "tips_ar": ["اضف 3 مهارات على الاقل"],
        }
        with patch("apps.profiles.services.generate_craftsman_profile", return_value=mocked) as m:
            resp = client.post("/api/v1/craftsmen/me/profile-assistant", {"use_llm": False}, format="json")
        assert resp.status_code == 200
        assert resp.json()["headline_ar"] == mocked["headline_ar"]
        m.assert_called_once()
