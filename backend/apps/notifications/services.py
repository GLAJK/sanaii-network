"""Persistent notification creation and transaction-safe WebSocket broadcasting."""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone

from .models import Notification

logger = logging.getLogger(__name__)


def _broadcast_notification(notification_data: dict, recipient_id: str) -> None:
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    try:
        async_to_sync(channel_layer.group_send)(
            f"user_notifications_{recipient_id}",
            {"type": "notify.message", "notification": notification_data},
        )
    except Exception as exc:
        logger.warning("Failed to broadcast WebSocket notification: %s", type(exc).__name__)


def create_notification(
    *,
    recipient,
    event_type: str,
    title: str,
    body: str,
    payload: dict | None = None,
) -> Notification:
    notif = Notification.objects.create(
        recipient=recipient,
        event_type=event_type,
        title=title,
        body=body,
        payload=payload or {},
    )
    serialized = {
        "id": str(notif.id),
        "event_type": notif.event_type,
        "title": notif.title,
        "body": notif.body,
        "payload": notif.payload,
        "is_read": notif.is_read,
        "created_at": notif.created_at.isoformat(),
    }
    recipient_id = str(recipient.id)
    transaction.on_commit(lambda: _broadcast_notification(serialized, recipient_id))
    return notif


def mark_notification_read(*, notification: Notification) -> Notification:
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at", "updated_at"])
    return notification


def mark_all_notifications_read(*, user) -> int:
    return Notification.objects.filter(recipient=user, is_read=False).update(
        is_read=True,
        read_at=timezone.now(),
    )
