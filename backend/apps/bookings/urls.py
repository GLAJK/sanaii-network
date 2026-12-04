from django.urls import path

from .views import (
    BookingCancelView,
    BookingCompleteView,
    BookingConfirmView,
    BookingDetailView,
    BookingListCreateView,
    BookingRescheduleView,
    BookingStartView,
    JobAssignmentsListView,
)

urlpatterns = [
    path("bookings", BookingListCreateView.as_view(), name="booking-list-create"),
    path("bookings/<uuid:id>", BookingDetailView.as_view(), name="booking-detail"),
    path("bookings/<uuid:id>/confirm", BookingConfirmView.as_view(), name="booking-confirm"),
    path("bookings/<uuid:id>/reschedule", BookingRescheduleView.as_view(), name="booking-reschedule"),
    path("bookings/<uuid:id>/start", BookingStartView.as_view(), name="booking-start"),
    path("bookings/<uuid:id>/complete", BookingCompleteView.as_view(), name="booking-complete"),
    path("bookings/<uuid:id>/cancel", BookingCancelView.as_view(), name="booking-cancel"),
    path("jobs/<uuid:id>/assignments", JobAssignmentsListView.as_view(), name="job-assignments"),
]
