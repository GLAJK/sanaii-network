"""Review submission, server-computed behavioral metadata, AI moderation, and rating aggregation."""
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Avg, Count
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import SubAdminScope, User
from apps.ai_integration.client import AIServiceClientError
from apps.ai_integration.services import analyze_review_text, summarize_craftsman_reviews
from apps.bookings.models import Booking, BookingStatus
from apps.common.exceptions import ConflictError, ExternalServiceError
from apps.notifications.models import NotificationEventType
from apps.notifications.services import create_notification
from apps.profiles.models import CraftsmanProfile

from .models import Review, ReviewModerationStatus


def recalculate_craftsman_rating(craftsman: CraftsmanProfile) -> None:
    """Recalculate craftsman average rating and review count from PUBLISHED reviews only."""
    agg = Review.objects.filter(
        craftsman=craftsman,
        moderation_status=ReviewModerationStatus.PUBLISHED,
    ).aggregate(avg=Avg("rating"), cnt=Count("id"))
    craftsman.average_rating = Decimal(str(round(agg["avg"] or 0.0, 2)))
    craftsman.review_count = agg["cnt"] or 0
    craftsman.save(update_fields=["average_rating", "review_count", "updated_at"])


def _notify_moderators_for_flagged_review(review: Review) -> None:
    category = review.craftsman.category
    if category:
        for scope in SubAdminScope.objects.filter(category=category).select_related("user"):
            create_notification(
                recipient=scope.user,
                event_type=NotificationEventType.MODERATION_DECISION,
                title="Flagged review requires moderation",
                body=f"A review ({review.ai_label}) was flagged for moderation.",
                payload={"review_id": str(review.id), "craftsman_id": str(review.craftsman_id)},
            )


@transaction.atomic
def submit_review(*, booking: Booking, reviewer: User, rating: int, text: str) -> Review:
    if booking.client_id != reviewer.id:
        raise PermissionDenied("Only the client who hired the craftsman can leave a review.")
    if booking.status != BookingStatus.COMPLETED:
        raise ValidationError({"booking": "Reviews can only be submitted after the booking is completed."})
    if hasattr(booking, "review"):
        raise ConflictError("A review has already been submitted for this booking.")

    now = timezone.now()
    # Server-calculated behavioral metadata (never trusted from client)
    account_age_days = max(0, (now - reviewer.date_joined).days)
    reviews_last_24h = Review.objects.filter(
        reviewer=reviewer,
        created_at__gte=now - timedelta(hours=24),
    ).count()
    completed_ref = booking.completed_at or booking.updated_at
    minutes_since_job = max(0, int((now - completed_ref).total_seconds() // 60))
    existing_reviews = list(
        Review.objects.filter(
            craftsman=booking.craftsman,
            moderation_status=ReviewModerationStatus.PUBLISHED,
        ).values_list("text", flat=True)[:50]
    )

    ai_label = "unknown"
    ai_probs: dict = {}
    ai_action = "hold_for_moderator"
    ai_reasons: list = []
    mod_status = ReviewModerationStatus.PENDING_MODERATION

    try:
        res = analyze_review_text(
            text=text,
            rating=rating,
            account_age_days=account_age_days,
            reviews_last_24h=reviews_last_24h,
            minutes_since_job=minutes_since_job,
            existing_reviews=existing_reviews,
        )
        ai_label = res.get("label", "unknown")
        ai_probs = res.get("probabilities", {})
        ai_action = res.get("suggested_action", "hold_for_moderator")
        ai_reasons = res.get("reasons_ar", [])

        if ai_action == "publish" and ai_label == "genuine":
            mod_status = ReviewModerationStatus.PUBLISHED
        elif ai_action == "hide_and_notify_moderator":
            mod_status = ReviewModerationStatus.HIDDEN
        else:
            mod_status = ReviewModerationStatus.PENDING_MODERATION
    except (ExternalServiceError, AIServiceClientError):
        ai_action = "manual_fallback"
        mod_status = ReviewModerationStatus.PENDING_MODERATION

    try:
        review = Review.objects.create(
            booking=booking,
            reviewer=reviewer,
            craftsman=booking.craftsman,
            rating=rating,
            text=text.strip(),
            ai_label=ai_label,
            ai_probabilities=ai_probs,
            ai_suggested_action=ai_action,
            ai_reasons=ai_reasons,
            moderation_status=mod_status,
        )
    except IntegrityError as exc:
        raise ConflictError("A review already exists for this booking.") from exc

    if mod_status == ReviewModerationStatus.PUBLISHED:
        recalculate_craftsman_rating(booking.craftsman)
        create_notification(
            recipient=booking.craftsman.user,
            event_type=NotificationEventType.NEW_REVIEW,
            title="New review received",
            body=f"You received a {rating}-star review.",
            payload={"review_id": str(review.id), "booking_id": str(booking.id)},
        )
    else:
        _notify_moderators_for_flagged_review(review)

    return review


def get_craftsman_reviews_summary(craftsman: CraftsmanProfile) -> dict:
    published = list(
        Review.objects.filter(
            craftsman=craftsman,
            moderation_status=ReviewModerationStatus.PUBLISHED,
        ).values("text", "rating")
    )
    if not published:
        return {
            "craftsman_id": str(craftsman.id),
            "n_used": 0,
            "n_excluded": 0,
            "avg_rating": None,
            "aspects": {},
            "summary_ar": "لا توجد تقييمات منشورة كافية للتلخيص.",
            "fallback_mode": False,
        }
    try:
        res = summarize_craftsman_reviews(published)
        return {"craftsman_id": str(craftsman.id), "fallback_mode": False, **res}
    except (ExternalServiceError, AIServiceClientError):
        return {
            "craftsman_id": str(craftsman.id),
            "n_used": len(published),
            "n_excluded": 0,
            "avg_rating": float(craftsman.average_rating),
            "aspects": {},
            "summary_ar": f"متوسط التقييم {float(craftsman.average_rating):.1f} من 5 بناءً على {len(published)} تقييم منشور.",
            "fallback_mode": True,
        }
