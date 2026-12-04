"""WebSocket consumer for /ws/conversations/{conversation_id}/."""
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User

from .models import Conversation, ConversationParticipant
from .services import mark_conversation_read, send_message


@database_sync_to_async
def _is_member(conversation_id: str, user_id) -> bool:
    return ConversationParticipant.objects.filter(
        conversation_id=conversation_id,
        user_id=user_id,
    ).exists()


@database_sync_to_async
def _persist_and_broadcast(conversation_id: str, user_id, body: str) -> dict:
    user = User.objects.get(id=user_id)
    conv = Conversation.objects.get(id=conversation_id)
    msg = send_message(conversation=conv, sender=user, body=body)
    return {
        "id": str(msg.id),
        "conversation_id": str(conv.id),
        "sender_id": str(user.id),
        "body": msg.body,
        "created_at": msg.created_at.isoformat(),
    }


@database_sync_to_async
def _mark_read(conversation_id: str, user_id, message_id=None) -> int:
    user = User.objects.get(id=user_id)
    conv = Conversation.objects.get(id=conversation_id)
    return mark_conversation_read(conversation=conv, user=user, message_id=message_id)


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        self.conversation_id = str(self.scope["url_route"]["kwargs"]["conversation_id"])

        if not user or not user.is_authenticated or not user.is_active or getattr(user, "is_suspended", False):
            await self.close(code=4001)
            return

        if not await _is_member(self.conversation_id, user.id):
            await self.close(code=4003)
            return

        self.user = user
        self.group_name = f"conversation_{self.conversation_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        action = content.get("action", "send_message")
        try:
            if action == "send_message":
                body = (content.get("body") or "").strip()
                if not body:
                    await self.send_json({"type": "error", "message": "Message body cannot be empty."})
                    return
                await _persist_and_broadcast(self.conversation_id, self.user.id, body)
            elif action == "mark_read":
                await _mark_read(self.conversation_id, self.user.id, content.get("message_id"))
            else:
                await self.send_json({"type": "error", "message": f"Unknown action: {action}"})
        except PermissionDenied as exc:
            await self.send_json({"type": "error", "message": str(exc)})
            await self.close(code=4003)
        except ValidationError as exc:
            await self.send_json({"type": "error", "message": str(exc)})

    async def chat_event(self, event):
        await self.send_json(event["payload"])
