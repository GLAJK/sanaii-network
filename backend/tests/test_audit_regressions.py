"""Regression tests for critical & high-severity engineering audit findings."""
from io import BytesIO

import pytest
from channels.testing import WebsocketCommunicator
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.accounts.services import issue_tokens_for_user
from apps.categories.models import Category
from apps.common.validators import sanitize_upload_filename
from apps.jobs.models import Job, JobCreatorType, JobStatus
from apps.profiles.models import CraftsmanProfile
from config.asgi import application


@pytest.mark.django_db
class TestAuditRegressions:
    def test_malicious_file_uploads_rejected_across_messages_reports_and_company_docs(
        self, auth_client, customer_user, craftsman_user, company2_user
    ):
        cust = auth_client(customer_user)
        comp = auth_client(company2_user)

        exe_file = SimpleUploadedFile("payload.exe", b"MZ-not-valid", content_type="application/octet-stream")
        fake_pdf = SimpleUploadedFile("evil.pdf", b"<script>alert(1)</script>", content_type="application/pdf")

        # 1. Message attachment validation
        conv_id = cust.post(
            "/api/v1/conversations",
            {"recipient_id": str(craftsman_user.id), "title": "test"},
            format="json",
        ).json()["id"]
        assert (
            cust.post(
                f"/api/v1/conversations/{conv_id}/messages",
                {"body": "hi", "attachment": exe_file},
                format="multipart",
            ).status_code
            == 400
        )

        # 2. Abuse report evidence validation
        exe_file.seek(0)
        assert (
            cust.post(
                "/api/v1/reports",
                {
                    "target_type": "craftsman",
                    "target_id": str(craftsman_user.craftsman_profile.id),
                    "reason": "spam",
                    "evidence": fake_pdf,
                },
                format="multipart",
            ).status_code
            == 400
        )

        # 3. Company verification document validation
        fake_pdf.seek(0)
        assert (
            comp.post(
                "/api/v1/company-verifications",
                {
                    "business_registration_number": "CR-111",
                    "commercial_register": fake_pdf,
                    "tax_card": SimpleUploadedFile("tax.pdf", b"%PDF-1.4\n%%EOF", content_type="application/pdf"),
                },
                format="multipart",
            ).status_code
            == 400
        )

    def test_multi_worker_company_job_stays_open_after_first_direct_booking_confirm(
        self, auth_client, company_user, craftsman_user, craftsman2_user
    ):
        comp = auth_client(company_user)
        c1 = auth_client(craftsman_user)
        c2 = auth_client(craftsman2_user)

        p2 = craftsman2_user.craftsman_profile
        p2.is_verified = True
        p2.save(update_fields=["is_verified"])

        job_id = comp.post(
            "/api/v1/jobs",
            {
                "title": "مطلوب ٢ فنيين",
                "description": "صيانة دورية",
                "city": "القاهرة",
                "category_slug": "plumbing",
                "workers_needed": 2,
                "run_ai_classification": False,
            },
            format="json",
        ).json()["id"]

        # Direct hire 1st craftsman -> craftsman1 confirms -> job still allows 2nd quote
        b1_id = comp.post(
            "/api/v1/bookings",
            {"job_id": job_id, "craftsman_id": str(craftsman_user.craftsman_profile.id)},
            format="json",
        ).json()["id"]
        assert c1.post(f"/api/v1/bookings/{b1_id}/confirm").status_code == 200
        assert comp.get(f"/api/v1/jobs/{job_id}").json()["status"] == "open"

        # Cannot shrink workers_needed below active bookings count
        assert comp.patch(f"/api/v1/jobs/{job_id}", {"workers_needed": 0}, format="json").status_code == 400

        # 2nd craftsman can still quote!
        q2_resp = c2.post(
            f"/api/v1/jobs/{job_id}/quotes",
            {"proposed_price_egp": "800.00", "description": "متاح"},
            format="json",
        )
        assert q2_resp.status_code == 201

    def test_job_cancellation_cascades_to_bookings_and_terminal_booking_cannot_be_patched(
        self, auth_client, customer_user, craftsman_user
    ):
        cust = auth_client(customer_user)
        c1 = auth_client(craftsman_user)

        job_id = cust.post(
            "/api/v1/jobs",
            {
                "title": "تغيير محبس",
                "description": "محبس مياه",
                "city": "القاهرة",
                "category_slug": "plumbing",
                "run_ai_classification": False,
            },
            format="json",
        ).json()["id"]
        q_id = c1.post(
            f"/api/v1/jobs/{job_id}/quotes",
            {"proposed_price_egp": "200.00", "description": "اليوم"},
            format="json",
        ).json()["id"]
        b_id = cust.post(f"/api/v1/quotes/{q_id}/accept", {}, format="json").json()["booking"]["id"]

        # Cancelling job cancels active booking
        assert cust.post(f"/api/v1/jobs/{job_id}/cancel").status_code == 200
        assert cust.get(f"/api/v1/bookings/{b_id}").json()["status"] == "cancelled"

        # Terminal cancelled booking rejects schedule PATCH
        assert cust.patch(f"/api/v1/bookings/{b_id}", {"notes": "late edit"}, format="json").status_code == 400

    def test_suspended_user_token_refresh_and_closed_job_image_upload_blocked(
        self, api_client, auth_client, customer_user, make_image_file
    ):
        # Suspended user cannot refresh an existing refresh token
        login = api_client.post(
            "/api/v1/auth/login",
            {"email": customer_user.email, "password": "StrongPass123!"},
            format="json",
        )
        assert login.status_code == 200
        refresh_token = login.json()["tokens"]["refresh"]

        cust = auth_client(customer_user)
        job_id = cust.post(
            "/api/v1/jobs",
            {
                "title": "شغل مغلق",
                "description": "تفاصيل",
                "city": "القاهرة",
                "category_slug": "plumbing",
                "run_ai_classification": False,
            },
            format="json",
        ).json()["id"]
        assert cust.post(f"/api/v1/jobs/{job_id}/close").status_code == 200
        assert (
            cust.post(
                f"/api/v1/jobs/{job_id}/images",
                {"images": [make_image_file("closed.jpg")]},
                format="multipart",
            ).status_code
            == 400
        )

        customer_user.is_suspended = True
        customer_user.save(update_fields=["is_suspended"])
        ref = api_client.post("/api/v1/auth/token/refresh", {"refresh": refresh_token}, format="json")
        assert ref.status_code == 401

    def test_spoofed_image_mime_gif_and_filename_sanitization(self, auth_client, craftsman_user, make_image_file):
        c1 = auth_client(craftsman_user)
        item_id = c1.post("/api/v1/craftsmen/me/portfolio", {"title": "عمل"}, format="json").json()["id"]

        # GIF binary disguised as .jpg rejected
        gif_buf = BytesIO()
        Image.new("RGB", (10, 10)).save(gif_buf, format="GIF")
        fake_jpg = SimpleUploadedFile("fake.jpg", gif_buf.getvalue(), content_type="image/jpeg")
        assert (
            c1.post(f"/api/v1/craftsmen/me/portfolio/{item_id}/images", {"images": [fake_jpg]}, format="multipart").status_code
            == 400
        )

        # Valid JPEG bytes with text/html MIME rejected
        real_img = make_image_file("ok.jpg")
        bad_mime = SimpleUploadedFile("ok.jpg", real_img.read(), content_type="text/html")
        assert (
            c1.post(f"/api/v1/craftsmen/me/portfolio/{item_id}/images", {"images": [bad_mime]}, format="multipart").status_code
            == 400
        )

        assert sanitize_upload_filename("../../etc/passwd.jpg") == "passwd.jpg"

    def test_invalid_query_params_budgets_booking_times_and_draft_job_chat(
        self, api_client, auth_client, customer_user, craftsman_user
    ):
        # Invalid discovery numeric filters return 400 (not 500)
        assert api_client.get("/api/v1/craftsmen?min_rating=not_a_number").status_code == 400
        assert api_client.get("/api/v1/craftsmen?lat=bad&lon=31.2").status_code == 400
        assert api_client.get("/api/v1/craftsmen?min_experience=xyz").status_code == 400

        cust = auth_client(customer_user)
        # Invalid budget range rejected
        assert (
            cust.post(
                "/api/v1/jobs",
                {
                    "title": "test",
                    "description": "test",
                    "city": "القاهرة",
                    "category_slug": "plumbing",
                    "budget_min_egp": "1000.00",
                    "budget_max_egp": "200.00",
                    "run_ai_classification": False,
                },
                format="json",
            ).status_code
            == 400
        )

        # Draft job cannot be used to open conversation by craftsman
        cat = Category.objects.get(slug="plumbing")
        draft_job = Job.objects.create(
            owner=customer_user,
            creator_type=JobCreatorType.CUSTOMER,
            title="Draft",
            description="Draft",
            category=cat,
            city="القاهرة",
            latitude=30.0444,
            longitude=31.2357,
            status=JobStatus.DRAFT,
        )
        c1 = auth_client(craftsman_user)
        assert (
            c1.post(
                "/api/v1/conversations",
                {"recipient_id": str(customer_user.id), "job_id": str(draft_job.id)},
                format="json",
            ).status_code
            == 403
        )

        # Invalid booking time window (start_time >= end_time)
        open_job = Job.objects.create(
            owner=customer_user,
            creator_type=JobCreatorType.CUSTOMER,
            title="Open",
            description="Open",
            category=cat,
            city="القاهرة",
            latitude=30.0444,
            longitude=31.2357,
            status=JobStatus.OPEN,
        )
        assert (
            cust.post(
                "/api/v1/bookings",
                {
                    "job_id": str(open_job.id),
                    "craftsman_id": str(craftsman_user.craftsman_profile.id),
                    "start_time": "14:00:00",
                    "end_time": "12:00:00",
                },
                format="json",
            ).status_code
            == 400
        )

        # Healthcheck includes database and cache status
        health = api_client.get("/api/v1/health/")
        assert health.status_code == 200
        assert health.json()["database"] == "ok"
        assert health.json()["cache"] == "ok"


@pytest.mark.django_db(transaction=True)
@pytest.mark.asyncio
async def test_suspended_user_mid_websocket_session_blocked_from_sending(
    auth_client, customer_user, craftsman_user
):
    from asgiref.sync import sync_to_async

    def setup():
        c = auth_client(customer_user)
        conv_id = c.post(
            "/api/v1/conversations",
            {"recipient_id": str(craftsman_user.id), "title": "live"},
            format="json",
        ).json()["id"]
        token = issue_tokens_for_user(customer_user)["access"]
        return conv_id, token

    conv_id, token = await sync_to_async(setup)()
    comm = WebsocketCommunicator(application, f"/ws/conversations/{conv_id}/?token={token}")
    ok, _ = await comm.connect()
    assert ok is True

    def suspend_user():
        customer_user.is_suspended = True
        customer_user.save(update_fields=["is_suspended"])

    await sync_to_async(suspend_user)()
    await comm.send_json_to({"action": "send_message", "body": "message after suspension"})
    err = await comm.receive_json_from()
    assert err["type"] == "error"
    await comm.disconnect()
