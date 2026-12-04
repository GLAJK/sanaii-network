"""Tests for Main Admin & trade-scoped Sub-Admin administration, moderation, and audit logs."""
from unittest.mock import patch

import pytest

from apps.categories.models import Category
from apps.moderation.models import AbuseReport
from apps.verification.models import CraftsmanApplication


@pytest.mark.django_db
class TestAdministration:
    def test_sub_admin_trade_isolation_and_main_admin_platform_controls(
        self,
        auth_client,
        main_admin_user,
        plumbing_sub_admin,
        mechanics_sub_admin,
        craftsman2_user,
        customer_user,
    ):
        plumbing = Category.objects.get(slug="plumbing")
        app = CraftsmanApplication.objects.create(
            craftsman=craftsman2_user.craftsman_profile,
            full_name="كريم",
            birth_date="1990-01-01",
            gender="male",
            governorate="القاهرة",
            phone="01055566677",
            category=plumbing,
            national_id_hmac="a" * 64,
        )
        report = AbuseReport.objects.create(
            reporter=customer_user,
            target_type="craftsman",
            target_id=craftsman2_user.craftsman_profile.id,
            trade_category=plumbing,
            reason="مخالفة",
        )

        mech_client = auth_client(mechanics_sub_admin)
        plumb_client = auth_client(plumbing_sub_admin)
        main_client = auth_client(main_admin_user)

        # Mechanics sub-admin cannot see or act on plumbing application or report
        assert len(mech_client.get("/api/v1/admin/applications").json()["results"]) == 0
        assert mech_client.post(f"/api/v1/admin/applications/{app.id}/approve").status_code == 403
        assert len(mech_client.get("/api/v1/admin/reports").json()["results"]) == 0
        assert mech_client.post(f"/api/v1/admin/reports/{report.id}/resolve", {"status": "resolved"}).status_code == 403

        # Sub-admin cannot access Main-Admin-only endpoints
        assert mech_client.get("/api/v1/admin/categories").status_code == 403
        assert mech_client.post(f"/api/v1/admin/users/{customer_user.id}/suspend").status_code == 403

        # Plumbing sub-admin can view trade dashboard and resolve plumbing report
        dash_p = plumb_client.get("/api/v1/admin/dashboard")
        assert dash_p.status_code == 200
        assert dash_p.json()["scope"] == "trade"
        assert dash_p.json()["trade_category"]["slug"] == "plumbing"

        res_rep = plumb_client.post(
            f"/api/v1/admin/reports/{report.id}/resolve",
            {"status": "resolved", "resolution_note": "تم التعامل مع البلاغ"},
            format="json",
        )
        assert res_rep.status_code == 200
        assert res_rep.json()["status"] == "resolved"

        # Main Admin dashboard, Sub-Admin creation, category toggle, user suspension, and audit logs
        dash_m = main_client.get("/api/v1/admin/dashboard")
        assert dash_m.status_code == 200
        assert dash_m.json()["scope"] == "platform"
        assert dash_m.json()["users"]["total"] >= 4

        new_sub = main_client.post(
            "/api/v1/admin/sub-admins",
            {
                "email": "subadmin_elec@example.com",
                "password": "StrongPassSubAdmin!123",
                "full_name": "Electricity SubAdmin",
                "category_slug": "electricity",
            },
            format="json",
        )
        assert new_sub.status_code == 201
        assert new_sub.json()["trade_category"] == "electricity"

        assert main_client.post(f"/api/v1/admin/users/{customer_user.id}/suspend", {"reason": "spam"}, format="json").status_code == 200
        assert main_client.post(f"/api/v1/admin/users/{customer_user.id}/activate").status_code == 200

        logs = main_client.get("/api/v1/admin/audit-logs")
        assert logs.status_code == 200
        actions = [item["action"] for item in logs.json()["results"]]
        assert "sub_admin_created" in actions
        assert "user_suspended" in actions
        assert "user_activated" in actions
        assert "abuse_report_resolved" in actions
