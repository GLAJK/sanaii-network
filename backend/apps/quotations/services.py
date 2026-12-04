"""Quotation submission, acceptance, rejection, and concurrency-safe booking creation."""
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.bookings.services import create_booking_from_accepted_quote
from apps.common.exceptions import ConflictError, InvalidStateTransitionError
from apps.jobs.models import Job, JobCreatorType, JobStatus
from apps.jobs.services import transition_job_status
from apps.notifications.models import NotificationEventType
from apps.notifications.services import create_notification
from apps.profiles.models import CraftsmanProfile

from .models import Quote, QuoteStatus


@transaction.atomic
def submit_quote(*, job: Job, craftsman: CraftsmanProfile, data: dict) -> Quote:
    job = Job.objects.select_for_update().get(pk=job.pk)
    if job.status not in (JobStatus.OPEN, JobStatus.MATCHING):
        raise InvalidStateTransitionError(f"Cannot submit a quote for a job in '{job.status}' status.")
    if job.creator_type == JobCreatorType.COMPANY and not craftsman.is_verified:
        raise PermissionDenied("Only verified craftsmen can submit quotes on company workforce requests.")
    if job.category_id and craftsman.category_id and job.category_id != craftsman.category_id:
        raise ValidationError({"craftsman": "Your trade category does not match this job's trade."})

    try:
        quote = Quote.objects.create(
            job=job,
            craftsman=craftsman,
            proposed_price_egp=data["proposed_price_egp"],
            description=data["description"].strip(),
            estimated_duration_days=data.get("estimated_duration_days", 1),
            proposed_availability=(data.get("proposed_availability") or "").strip(),
            expires_at=data.get("expires_at"),
            status=QuoteStatus.PENDING,
        )
    except IntegrityError as exc:
        raise ConflictError("You already have an active quotation for this job.") from exc

    create_notification(
        recipient=job.owner,
        event_type=NotificationEventType.NEW_QUOTATION,
        title="New quotation received",
        body=f"{craftsman.full_name or 'A craftsman'} sent a quote for '{job.title}'.",
        payload={"job_id": str(job.id), "quote_id": str(quote.id)},
    )
    return quote


@transaction.atomic
def accept_quote(*, quote: Quote, actor: User, scheduled_date=None, notes: str = "") -> tuple[Quote, object]:
    quote = Quote.objects.select_for_update().select_related("job", "craftsman", "craftsman__user").get(pk=quote.pk)
    job = Job.objects.select_for_update().get(pk=quote.job_id)

    if job.owner_id != actor.id:
        raise PermissionDenied("Only the job owner can accept quotations.")
    if quote.status != QuoteStatus.PENDING:
        raise ConflictError(f"Quotation is already '{quote.status}' and cannot be accepted.")
    if quote.expires_at and quote.expires_at <= timezone.now():
        quote.status = QuoteStatus.EXPIRED
        quote.save(update_fields=["status", "updated_at"])
        raise InvalidStateTransitionError("This quotation has expired.")
    if job.status in (JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.CLOSED):
        raise InvalidStateTransitionError(f"Cannot accept quotations for a job in '{job.status}' status.")

    accepted_count = Quote.objects.filter(job=job, status=QuoteStatus.ACCEPTED).count()
    if accepted_count >= job.workers_needed:
        raise ConflictError("Required number of quotations/craftsmen have already been accepted for this job.")

    quote.status = QuoteStatus.ACCEPTED
    quote.save(update_fields=["status", "updated_at"])

    booking = create_booking_from_accepted_quote(
        job=job,
        quote=quote,
        scheduled_date=scheduled_date,
        notes=notes,
    )

    new_accepted_count = accepted_count + 1
    if new_accepted_count >= job.workers_needed:
        # Reject remaining pending quotes when all required positions are filled
        other_pending = Quote.objects.filter(job=job, status=QuoteStatus.PENDING).exclude(pk=quote.pk)
        for q in other_pending.select_related("craftsman__user"):
            create_notification(
                recipient=q.craftsman.user,
                event_type=NotificationEventType.QUOTE_REJECTED,
                title="Quotation not selected",
                body=f"Another quotation was selected for '{job.title}'.",
                payload={"job_id": str(job.id), "quote_id": str(q.id)},
            )
        other_pending.update(status=QuoteStatus.REJECTED)
        if job.status in (JobStatus.OPEN, JobStatus.MATCHING):
            transition_job_status(job, JobStatus.IN_PROGRESS)

    create_notification(
        recipient=quote.craftsman.user,
        event_type=NotificationEventType.QUOTE_ACCEPTED,
        title="Quotation accepted",
        body=f"Your quotation for '{job.title}' was accepted!",
        payload={"job_id": str(job.id), "quote_id": str(quote.id), "booking_id": str(booking.id)},
    )
    return quote, booking


@transaction.atomic
def reject_quote(*, quote: Quote, actor: User) -> Quote:
    quote = Quote.objects.select_for_update().select_related("job", "craftsman__user").get(pk=quote.pk)
    if quote.job.owner_id != actor.id:
        raise PermissionDenied("Only the job owner can reject quotations.")
    if quote.status != QuoteStatus.PENDING:
        raise InvalidStateTransitionError(f"Cannot reject a quotation in '{quote.status}' status.")

    quote.status = QuoteStatus.REJECTED
    quote.save(update_fields=["status", "updated_at"])

    create_notification(
        recipient=quote.craftsman.user,
        event_type=NotificationEventType.QUOTE_REJECTED,
        title="Quotation rejected",
        body=f"Your quotation for '{quote.job.title}' was rejected.",
        payload={"job_id": str(quote.job_id), "quote_id": str(quote.id)},
    )
    return quote


@transaction.atomic
def withdraw_quote(*, quote: Quote, actor: User) -> Quote:
    quote = Quote.objects.select_for_update().select_related("craftsman").get(pk=quote.pk)
    if quote.craftsman.user_id != actor.id:
        raise PermissionDenied("Only the quoting craftsman can withdraw this quotation.")
    if quote.status != QuoteStatus.PENDING:
        raise InvalidStateTransitionError(f"Cannot withdraw a quotation in '{quote.status}' status.")
    quote.status = QuoteStatus.WITHDRAWN
    quote.save(update_fields=["status", "updated_at"])
    return quote
