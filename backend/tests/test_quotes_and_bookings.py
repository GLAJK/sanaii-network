"""Tests for quotations, concurrency-safe acceptance, company multi-assignments, and bookings lifecycle."""
from datetime import date

import pytest


@pytest.mark.django_db
class TestQuotesAndBookings:
    def test_quote_submission_acceptance_duplicate_prevention_and_booking_lifecycle(
        self, auth_client, customer_user, customer2_user, craftsman_user, craftsman2_user
    ):
        cust = auth_client(customer_user)
        cust2 = auth_client(customer2_user)
        c1 = auth_client(craftsman_user)
        c2 = auth_client(craftsman2_user)

        job = cust.post(
            "/api/v1/jobs",
            {
                "title": "تركيب سخان",
                "description": "تركيب سخان جديد",
                "city": "القاهرة",
                "category_slug": "plumbing",
                "subcategory_slug": "heater",
                "run_ai_classification": False,
            },
            format="json",
        ).json()
        job_id = job["id"]

        # Craftsman 1 submits quote
        q1_resp = c1.post(
            f"/api/v1/jobs/{job_id}/quotes",
            {"proposed_price_egp": "450.00", "description": "سأقوم بالتركيب اليوم", "estimated_duration_days": 1},
            format="json",
        )
        assert q1_resp.status_code == 201
        q1_id = q1_resp.json()["id"]

        # Duplicate active quote prevented
        dup_q = c1.post(
            f"/api/v1/jobs/{job_id}/quotes",
            {"proposed_price_egp": "500.00", "description": "عرض آخر"},
            format="json",
        )
        assert dup_q.status_code == 409

        # Craftsman 2 submits competing quote
        q2_id = c2.post(
            f"/api/v1/jobs/{job_id}/quotes",
            {"proposed_price_egp": "400.00", "description": "عرض منافس"},
            format="json",
        ).json()["id"]

        # Unauthorized user cannot accept quote
        assert cust2.post(f"/api/v1/quotes/{q1_id}/accept", {}, format="json").status_code == 403
        assert c1.post(f"/api/v1/quotes/{q1_id}/accept", {}, format="json").status_code == 403

        # Owner accepts q1 -> creates Booking, rejects q2
        acc = cust.post(
            f"/api/v1/quotes/{q1_id}/accept",
            {"scheduled_date": "2026-12-10"},
            format="json",
        )
        assert acc.status_code == 200
        booking_id = acc.json()["booking"]["id"]
        assert acc.json()["quote"]["status"] == "accepted"

        # q2 was automatically rejected; re-accepting fails
        assert c2.get(f"/api/v1/quotes/{q2_id}").json()["status"] == "rejected"
        assert cust.post(f"/api/v1/quotes/{q2_id}/accept", {}, format="json").status_code == 409

        # Reschedule & confirm & start & complete
        resched = c1.post(
            f"/api/v1/bookings/{booking_id}/reschedule",
            {"new_date": "2026-12-12", "reason": "ظرف طارئ"},
            format="json",
        )
        assert resched.status_code == 200
        assert resched.json()["status"] == "reschedule_requested"

        # Craftsman cannot confirm their own reschedule request
        assert c1.post(f"/api/v1/bookings/{booking_id}/confirm").status_code == 403
        # Client confirms reschedule
        conf = cust.post(f"/api/v1/bookings/{booking_id}/confirm")
        assert conf.status_code == 200
        assert conf.json()["status"] == "confirmed"
        assert conf.json()["scheduled_date"] == "2026-12-12"

        assert c1.post(f"/api/v1/bookings/{booking_id}/start").status_code == 200
        comp = cust.post(f"/api/v1/bookings/{booking_id}/complete")
        assert comp.status_code == 200
        assert comp.json()["status"] == "completed"

        # Parent job transitioned to completed
        assert cust.get(f"/api/v1/jobs/{job_id}").json()["status"] == "completed"

    def test_company_multi_worker_quote_acceptance_and_assignments(
        self, auth_client, company_user, craftsman_user, craftsman2_user
    ):
        comp = auth_client(company_user)
        c1 = auth_client(craftsman_user)
        c2 = auth_client(craftsman2_user)

        req_id = comp.post(
            "/api/v1/jobs",
            {
                "title": "صيانة شبكة المياه",
                "description": "مطلوب ٢ سباكين",
                "city": "القاهرة",
                "category_slug": "plumbing",
                "workers_needed": 2,
                "run_ai_classification": False,
            },
            format="json",
        ).json()["id"]

        # Unverified craftsman2 cannot quote on company requests
        assert (
            c2.post(
                f"/api/v1/jobs/{req_id}/quotes",
                {"proposed_price_egp": "1500.00", "description": "عرض"},
                format="json",
            ).status_code
            == 403
        )

        # Verify craftsman2 and submit quote from both
        p2 = craftsman2_user.craftsman_profile
        p2.is_verified = True
        p2.save(update_fields=["is_verified"])

        q1 = c1.post(f"/api/v1/jobs/{req_id}/quotes", {"proposed_price_egp": "1500", "description": "عرض 1"}, format="json").json()["id"]
        q2 = c2.post(f"/api/v1/jobs/{req_id}/quotes", {"proposed_price_egp": "1600", "description": "عرض 2"}, format="json").json()["id"]

        assert comp.post(f"/api/v1/quotes/{q1}/accept", {}, format="json").status_code == 200
        assert comp.post(f"/api/v1/quotes/{q2}/accept", {}, format="json").status_code == 200

        assigns = comp.get(f"/api/v1/jobs/{req_id}/assignments")
        assert assigns.status_code == 200
        assert assigns.json()["workers_needed"] == 2
        assert len(assigns.json()["assignments"]) == 2
