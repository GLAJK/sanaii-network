from django.urls import path

from .views import (
    BookingReviewCreateView,
    CraftsmanReviewsListView,
    CraftsmanReviewsSummaryView,
)

urlpatterns = [
    path("bookings/<uuid:id>/reviews", BookingReviewCreateView.as_view(), name="booking-review-create"),
    path("craftsmen/<uuid:id>/reviews", CraftsmanReviewsListView.as_view(), name="craftsman-reviews-list"),
    path("craftsmen/<uuid:id>/reviews/summary", CraftsmanReviewsSummaryView.as_view(), name="craftsman-reviews-summary"),
]
