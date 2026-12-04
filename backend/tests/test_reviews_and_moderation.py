"""Tests for review eligibility, server-calculated behavioral metadata, AI moderation, summary, and abuse reports."""
from unittest.mock import patch

import pytest

from apps.bookings.models import Booking, BookingStatus
from apps.categories.models import Category
from apps.jobs.models import Job, JobCreatorType


@pytest.mark.django_db
class TestReviewsAndModeration:
    def _create_completed_booking(self, customer, craftsman, status=BookingStatus.COMPLETED):
        cat = Category.objects.get(slug="plumbing")
        job = Job.objects.create(
            owner=customer,
            creator_type=JobCreatorType.CUSTOMER,
            title="صيانة",
            description="صيانة سباكة",
            category=cat,
            city="القاهرة",
            latitude=30.0444,
            longitude=31.2357,
        )
        return Booking.objects.create(
            job=job,
            client=customer,
            craftsman=craftsman.craftsman_profile,
            status=status,
        )

    def test_review_requires_completed_booking_and_one_per_booking(self, auth_client, customer_user, craftsman_user):
        cust = auth_client(customer_user)
        pending_booking = self._create_completed_booking(customer_user, craftsman_user, status=BookingStatus.CONFIRMED)
        assert (
            cust.post(
                f"/api/v1/bookings/{pending_booking.id}/reviews",
                {"rating": 5, "text": "شغل ممتاز"},
                format="json",
            ).status_code
            == 400
        )

        completed_booking = self._create_completed_booking(customer_user, craftsman_user, status=BookingStatus.COMPLETED)
        genuine_ai = {
            "label": "genuine",
            "probabilities": {"genuine": 0.94, "fake": 0.04, "abusive": 0.02},
            "suggested_action": "publish",
            "reasons_ar": [],
        }
        with patch("apps.reviews.services.analyze_review_text", return_value=genuine_ai) as mock_ai:
            r1 = cust.post(
                f"/api/v1/bookings/{completed_booking.id}/reviews",
                {
                    "rating": 5,
                    "text": "جه في ميعاده والشغل متقن جدا",
                    # Attempted client spoofing of behavioral metadata should be ignored
                    "account_age_days": 9999,
                    "reviews_last_24h": 0,
                },
                format="json",
            )
        assert r1.status_code == 201
        assert r1.json()["moderation_status"] == "published"
        assert "account_age_days" in mock_ai.call_args.kwargs

        # Duplicate review on same booking rejected
        assert (
            cust.post(
                f"/api/v1/bookings/{completed_booking.id}/reviews",
                {"rating": 4, "text": "تقييم مكرر"},
                format="json",
            ).status_code
            == 409
        )

        # Craftsman rating updated from genuine published review
        craftsman_user.craftsman_profile.refresh_from_db()
        assert float(craftsman_user.craftsman_profile.average_rating) == 5.0
        assert craftsman_user.craftsman_profile.review_count == 1

    def test_fake_and_abusive_reviews_held_or_hidden_and_excluded_from_rating(
        self, auth_client, customer_user, craftsman_user, api_client
    ):
        cust = auth_client(customer_user)
        b_fake = self._create_completed_booking(customer_user, craftsman_user)
        b_abuse = self._create_completed_booking(customer_user, craftsman_user)

        with patch(
            "apps.reviews.services.analyze_review_text",
            return_value={
                "label": "fake",
                "probabilities": {"genuine": 0.1, "fake": 0.85, "abusive": 0.05},
                "suggested_action": "hold_for_moderator",
                "reasons_ar": ["حساب المقيّم جديد جدا"],
            },
        ):
            r_fake = cust.post(
                f"/api/v1/bookings/{b_fake.id}/reviews",
                {"rating": 1, "text": "افضل صنايعي 100%"},
                format="json",
            )
        assert r_fake.status_code == 201
        assert r_fake.json()["moderation_status"] == "pending_moderation"

        with patch(
            "apps.reviews.services.analyze_review_text",
            return_value={
                "label": "abusive",
                "probabilities": {"genuine": 0.02, "fake": 0.03, "abusive": 0.95},
                "suggested_action": "hide_and_notify_moderator",
                "reasons_ar": ["يحتوي على ألفاظ مسيئة"],
            },
        ):
            r_abuse = cust.post(
                f"/api/v1/bookings/{b_abuse.id}/reviews",
                {"rating": 1, "text": "الفاظ مسيئة"},
                format="json",
            )
        assert r_abuse.status_code == 201
        assert r_abuse.json()["moderation_status"] == "hidden"

        # Public review list & aggregate exclude held/hidden reviews
        pub = api_client.get(f"/api/v1/craftsmen/{craftsman_user.craftsman_profile.id}/reviews")
        assert pub.status_code == 200
        assert pub.json()["count"] == 0

    def test_abuse_reporting_create_and_list_mine(self, auth_client, customer_user, craftsman_user):
        cust = auth_client(customer_user)
        resp = cust.post(
            "/api/v1/reports",
            {
                "target_type": "craftsman",
                "target_id": str(craftsman_user.craftsman_profile.id),
                "reason": "سلوك غير مهني",
                "description": "تفاصيل البلاغ",
            },
            format="json",
        )
        assert resp.status_code == 201
        assert resp.json()["trade_category_slug"] == "plumbing"

        mine = cust.get("/api/v1/reports/me")
        assert mine.status_code == 200
        assert mine.json()["count"] == 1
