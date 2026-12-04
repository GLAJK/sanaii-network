"""Conversation creation, message persistence, read receipts, and transaction-safe WS broadcast."""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.bookings.models import Booking
from apps.jobs.models import Job, JobStatus
from apps.notifications.models import NotificationEventType
from apps.notifications.services import create_notification

from .models import Conversation, ConversationParticipant, Message, MessageReadStatus

logger = logging.getLogger(__name__)


def _broadcast_chat_event(conversation_id: str, event_payload: dict) -> None:
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    try:
        async_to_sync(channel_layer.group_send)(
            f"conversation_{conversation_id}",
            {"type": "chat.event", "payload": event_payload},
        )
    except Exception as exc:
        logger.warning("Failed to broadcast chat event: %s", type(exc).__name__)


def assert_conversation_member(conversation: Conversation, user: User) -> ConversationParticipant:
    participant = ConversationParticipant.objects.filter(conversation=conversation, user=user).first()
    if participant is None:
        raise PermissionDenied("You are not a participant in this conversation.")
    return participant


@transaction.atomic
def get_or_create_conversation(
    *,
    initiator: User,
    recipient: User,
    job: Job | None = None,
    booking: Booking | None = None,
    title: str = "",
) -> Conversation:
    if initiator.id == recipient.id:
        raise ValidationError({"recipient_id": "Cannot start a conversation with yourself."})
    if not recipient.is_active or recipient.is_suspended:
        raise ValidationError({"recipient_id": "Recipient account is inactive or suspended."})

    if booking is not None:
        if initiator.id not in (booking.client_id, booking.craftsman.user_id) or recipient.id not in (
            booking.client_id,
            booking.craftsman.user_id,
        ):
            raise PermissionDenied("Users must be participants of the referenced booking.")
        existing = Conversation.objects.filter(booking=booking).first()
        if existing:
            return existing
        title = title or booking.job.title
        job = job or booking.job
    elif job is not None:
        if job.status == JobStatus.DRAFT:
            raise PermissionDenied("Cannot start a conversation on a draft job.")
        # Must involve the job owner
        if initiator.id != job.owner_id and recipient.id != job.owner_id:
            raise PermissionDenied("Job conversations must include the job owner.")
        existing = (
            Conversation.objects.filter(job=job, participants__user=initiator)
            .filter(participants__user=recipient)
            .first()
        )
        if existing:
            return existing
        title = title or job.title
    else:
        existing = (
            Conversation.objects.filter(job__isnull=True, booking__isnull=True, participants__user=initiator)
            .filter(participants__user=recipient)
            .first()
        )
        if existing:
            return existing

    conv = Conversation.objects.create(job=job, booking=booking, title=title)
    ConversationParticipant.objects.create(conversation=conv, user=initiator)
    ConversationParticipant.objects.create(conversation=conv, user=recipient)
    return conv


@transaction.atomic
def send_message(
    *,
    conversation: Conversation,
    sender: User,
    body: str,
    attachment=None,
) -> Message:
    if not sender.is_active or sender.is_suspended:
        raise PermissionDenied("Your account is inactive or suspended.")
    assert_conversation_member(conversation, sender)
    body_clean = (body or "").strip()
    if not body_clean and attachment is None:
        raise ValidationError({"body": "Message body cannot be empty."})

    # Persist message in PostgreSQL before broadcasting
    msg = Message.objects.create(
        conversation=conversation,
        sender=sender,
        body=body_clean,
        attachment=attachment,
    )
    Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())
    MessageReadStatus.objects.get_or_create(message=msg, user=sender)

    event_payload = {
        "type": "message",
        "message": {
            "id": str(msg.id),
            "conversation_id": str(conversation.id),
            "sender_id": str(sender.id),
            "sender_email": sender.email,
            "body": msg.body,
            "created_at": msg.created_at.isoformat(),
        },
    }
    conv_id = str(conversation.id)
    transaction.on_commit(lambda: _broadcast_chat_event(conv_id, event_payload))

    other_participants = conversation.participants.exclude(user=sender).select_related("user")
    for p in other_participants:
        create_notification(
            recipient=p.user,
            event_type=NotificationEventType.NEW_MESSAGE,
            title="New message",
            body=msg.body[:120] or "Sent an attachment",
            payload={"conversation_id": conv_id, "message_id": str(msg.id)},
        )

    return msg


@transaction.atomic
def mark_conversation_read(*, conversation: Conversation, user: User, message_id=None) -> int:
    participant = assert_conversation_member(conversation, user)
    now = timezone.now()
    unread_qs = conversation.messages.exclude(sender=user).exclude(read_statuses__user=user)
    if message_id:
        target = conversation.messages.filter(id=message_id).first()
        if target:
            unread_qs = unread_qs.filter(created_at__lte=target.created_at)

    read_records = [MessageReadStatus(message=m, user=user) for m in unread_qs]
    if read_records:
        MessageReadStatus.objects.bulk_create(read_records, ignore_conflicts=True)
    participant.last_read_at = now
    participant.save(update_fields=["last_read_at", "updated_at"])

    conv_id = str(conversation.id)
    payload = {
        "type": "read_receipt",
        "conversation_id": conv_id,
        "user_id": str(user.id),
        "read_at": now.isoformat(),
    }
    transaction.on_commit(lambda: _broadcast_chat_event(conv_id, payload))
    return len(read_records)
