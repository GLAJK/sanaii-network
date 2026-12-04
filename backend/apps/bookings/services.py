"""Booking & scheduling lifecycle service layer (no payment processing)."""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User, UserRole
from apps.common.exceptions import ConflictError, InvalidStateTransitionError
from apps.jobs.models import Job, JobCreatorType, JobStatus
from apps.jobs.services import transition_job_status
from apps.notifications.models import NotificationEventType
from apps.notifications.services import create_notification
from apps.profiles.models import CraftsmanProfile

from .models import Booking, BookingStatus

ALLOWED_BOOKING_TRANSITIONS: dict[str, set[str]] = {
    BookingStatus.REQUESTED: {BookingStatus.CONFIRMED, BookingStatus.RESCHEDULE_REQUESTED, BookingStatus.CANCELLED},
    BookingStatus.CONFIRMED: {
        BookingStatus.RESCHEDULE_REQUESTED,
        BookingStatus.IN_PROGRESS,
        BookingStatus.COMPLETED,
        BookingStatus.CANCELLED,
    },
    BookingStatus.RESCHEDULE_REQUESTED: {BookingStatus.CONFIRMED, BookingStatus.CANCELLED},
    BookingStatus.IN_PROGRESS: {BookingStatus.COMPLETED, BookingStatus.CANCELLED},
    BookingStatus.COMPLETED: set(),
    BookingStatus.CANCELLED: set(),
}


def _assert_participant(booking: Booking, user: User) -> str:
    if booking.client_id == user.id:
        return "client"
    if booking.craftsman.user_id == user.id:
        return "craftsman"
    raise PermissionDenied("You are not a participant of this booking.")


def _recalculate_craftsman_completion_metrics(craftsman: CraftsmanProfile) -> None:
    completed = Booking.objects.filter(craftsman=craftsman, status=BookingStatus.COMPLETED).count()
    cancelled = Booking.objects.filter(craftsman=craftsman, status=BookingStatus.CANCELLED).count()
    total = completed + cancelled
    rate = Decimal(str(round(completed / total, 3))) if total > 0 else Decimal("1.000")
    factory_jobs = Booking.objects.filter(
        craftsman=craftsman,
        status=BookingStatus.COMPLETED,
        job__creator_type=JobCreatorType.COMPANY,
    ).count()
    craftsman.completion_rate = rate
    craftsman.factory_jobs_count = factory_jobs
    craftsman.save(update_fields=["completion_rate", "factory_jobs_count", "updated_at"])


def _transition_booking(booking: Booking, target_status: str) -> None:
    allowed = ALLOWED_BOOKING_TRANSITIONS.get(booking.status, set())
    if target_status not in allowed:
        raise InvalidStateTransitionError(
            f"Cannot transition booking from '{booking.status}' to '{target_status}'.",
            details={"current_status": booking.status, "requested_status": target_status, "allowed": sorted(allowed)},
        )
    booking.status = target_status


@transaction.atomic
def create_direct_booking(
    *,
    client: User,
    job: Job,
    craftsman: CraftsmanProfile,
    scheduled_date=None,
    start_time=None,
    end_time=None,
    notes: str = "",
) -> Booking:
    """Create a direct hiring request (without prior quote) from client to craftsman."""
    if job.owner_id != client.id:
        raise PermissionDenied("Only the job owner can create hiring bookings for this job.")
    if job.status not in (JobStatus.OPEN, JobStatus.MATCHING, JobStatus.IN_PROGRESS):
        raise InvalidStateTransitionError(f"Cannot hire for a job in '{job.status}' status.")
    if not craftsman.user.is_active or craftsman.user.is_suspended:
        raise ValidationError({"craftsman_id": "Selected craftsman account is inactive or suspended."})
    if job.creator_type == JobCreatorType.COMPANY and not craftsman.is_verified:
        raise ValidationError({"craftsman_id": "Company workforce requests require verified craftsmen."})

    active_bookings = Booking.objects.select_for_update().filter(
        job=job,
    ).exclude(status=BookingStatus.CANCELLED)

    if active_bookings.filter(craftsman=craftsman).exists():
        raise ConflictError("This craftsman already has an active booking for this job.")
    if active_bookings.count() >= job.workers_needed:
        raise ConflictError("All worker positions for this job are already booked.")

    booking = Booking.objects.create(
        job=job,
        client=client,
        craftsman=craftsman,
        status=BookingStatus.REQUESTED,
        scheduled_date=scheduled_date,
        start_time=start_time,
        end_time=end_time,
        notes=notes,
    )
    create_notification(
        recipient=craftsman.user,
        event_type=NotificationEventType.HIRING_REQUEST,
        title="New hiring request",
        body=f"You have a hiring request for '{job.title}'.",
        payload={"booking_id": str(booking.id), "job_id": str(job.id)},
    )
    return booking


def create_booking_from_accepted_quote(*, job: Job, quote, scheduled_date=None, notes: str = "") -> Booking:
    """Called inside quote acceptance transaction."""
    return Booking.objects.create(
        job=job,
        quote=quote,
        client=job.owner,
        craftsman=quote.craftsman,
        status=BookingStatus.CONFIRMED,
        scheduled_date=scheduled_date,
        notes=notes,
    )


@transaction.atomic
def confirm_booking(*, booking: Booking, actor: User) -> Booking:
    booking = Booking.objects.select_for_update().get(pk=booking.pk)
    role = _assert_participant(booking, actor)

    if booking.status == BookingStatus.REQUESTED:
        if role != "craftsman":
            raise PermissionDenied("Only the assigned craftsman can confirm a hiring request.")
        _transition_booking(booking, BookingStatus.CONFIRMED)
        booking.save(update_fields=["status", "updated_at"])
        active_count = booking.job.bookings.exclude(status=BookingStatus.CANCELLED).count()
        if booking.job.status in (JobStatus.OPEN, JobStatus.MATCHING) and active_count >= booking.job.workers_needed:
            transition_job_status(booking.job, JobStatus.IN_PROGRESS)
        create_notification(
            recipient=booking.client,
            event_type=NotificationEventType.BOOKING_CONFIRMED,
            title="Booking confirmed",
            body=f"{booking.craftsman.full_name or 'The craftsman'} confirmed '{booking.job.title}'.",
            payload={"booking_id": str(booking.id), "job_id": str(booking.job_id)},
        )
        return booking

    if booking.status == BookingStatus.RESCHEDULE_REQUESTED:
        if booking.reschedule_requested_by_id == actor.id:
            raise PermissionDenied("The other party must confirm the requested reschedule.")
        _transition_booking(booking, BookingStatus.CONFIRMED)
        if booking.reschedule_requested_date:
            booking.scheduled_date = booking.reschedule_requested_date
        if booking.reschedule_requested_start_time:
            booking.start_time = booking.reschedule_requested_start_time
        booking.reschedule_requested_date = None
        booking.reschedule_requested_start_time = None
        booking.reschedule_requested_by = None
        booking.save()
        other = booking.client if role == "craftsman" else booking.craftsman.user
        create_notification(
            recipient=other,
            event_type=NotificationEventType.BOOKING_CONFIRMED,
            title="Reschedule confirmed",
            body=f"New schedule confirmed for '{booking.job.title}'.",
            payload={"booking_id": str(booking.id)},
        )
        return booking

    raise InvalidStateTransitionError(f"Booking in '{booking.status}' status cannot be confirmed.")


@transaction.atomic
def request_reschedule(
    *,
    booking: Booking,
    actor: User,
    new_date,
    new_start_time=None,
    reason: str = "",
) -> Booking:
    booking = Booking.objects.select_for_update().get(pk=booking.pk)
    role = _assert_participant(booking, actor)
    _transition_booking(booking, BookingStatus.RESCHEDULE_REQUESTED)
    booking.reschedule_requested_date = new_date
    booking.reschedule_requested_start_time = new_start_time
    booking.reschedule_requested_by = actor
    booking.reschedule_reason = reason
    booking.save()

    other = booking.craftsman.user if role == "client" else booking.client
    create_notification(
        recipient=other,
        event_type=NotificationEventType.SCHEDULE_CHANGE,
        title="Reschedule requested",
        body=f"A schedule change was requested for '{booking.job.title}'.",
        payload={"booking_id": str(booking.id), "new_date": new_date.isoformat()},
    )
    return booking


@transaction.atomic
def start_booking(*, booking: Booking, actor: User) -> Booking:
    booking = Booking.objects.select_for_update().get(pk=booking.pk)
    _assert_participant(booking, actor)
    _transition_booking(booking, BookingStatus.IN_PROGRESS)
    booking.save(update_fields=["status", "updated_at"])
    active_count = booking.job.bookings.exclude(status=BookingStatus.CANCELLED).count()
    if booking.job.status in (JobStatus.OPEN, JobStatus.MATCHING) and active_count >= booking.job.workers_needed:
        transition_job_status(booking.job, JobStatus.IN_PROGRESS)
    return booking


@transaction.atomic
def complete_booking(*, booking: Booking, actor: User) -> Booking:
    booking = Booking.objects.select_for_update().get(pk=booking.pk)
    role = _assert_participant(booking, actor)

    if role == "craftsman":
        if booking.status not in (BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS):
            raise InvalidStateTransitionError(f"Cannot mark completion in '{booking.status}' status.")
        booking.completion_confirmed_by_craftsman = True
        booking.save(update_fields=["completion_confirmed_by_craftsman", "updated_at"])
        create_notification(
            recipient=booking.client,
            event_type=NotificationEventType.BOOKING_COMPLETED,
            title="Work marked finished",
            body=f"Please confirm completion for '{booking.job.title}'.",
            payload={"booking_id": str(booking.id)},
        )
        return booking

    # Client confirms completion -> completes booking
    _transition_booking(booking, BookingStatus.COMPLETED)
    booking.completion_confirmed_by_client = True
    booking.completed_at = timezone.now()
    booking.save()

    _recalculate_craftsman_completion_metrics(booking.craftsman)

    # Transition parent job to completed if all active bookings are completed
    job = Job.objects.select_for_update().get(pk=booking.job_id)
    remaining_open = job.bookings.exclude(status__in=[BookingStatus.COMPLETED, BookingStatus.CANCELLED]).exists()
    if not remaining_open and job.status == JobStatus.IN_PROGRESS:
        transition_job_status(job, JobStatus.COMPLETED)

    create_notification(
        recipient=booking.craftsman.user,
        event_type=NotificationEventType.BOOKING_COMPLETED,
        title="Booking completed",
        body=f"Client confirmed completion for '{job.title}'.",
        payload={"booking_id": str(booking.id), "job_id": str(job.id)},
    )
    return booking


@transaction.atomic
def cancel_booking(*, booking: Booking, actor: User, reason: str = "") -> Booking:
    booking = Booking.objects.select_for_update().get(pk=booking.pk)
    role = _assert_participant(booking, actor)
    _transition_booking(booking, BookingStatus.CANCELLED)
    if reason:
        booking.notes = (booking.notes + f"\nCancellation reason: {reason}").strip()
    booking.save()

    _recalculate_craftsman_completion_metrics(booking.craftsman)

    other = booking.craftsman.user if role == "client" else booking.client
    create_notification(
        recipient=other,
        event_type=NotificationEventType.BOOKING_CANCELLED,
        title="Booking cancelled",
        body=f"Booking for '{booking.job.title}' was cancelled.",
        payload={"booking_id": str(booking.id)},
    )
    return booking
