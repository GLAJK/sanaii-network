from rest_framework import serializers

from apps.common.validators import validate_document_file

from .models import Conversation, ConversationParticipant, Message


class ParticipantSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)

    class Meta:
        model = ConversationParticipant
        fields = ("user_id", "email", "role", "last_read_at")


class MessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)
    sender_email = serializers.EmailField(source="sender.email", read_only=True)
    read_by = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ("id", "conversation_id", "sender_id", "sender_email", "body", "attachment", "read_by", "created_at")
        read_only_fields = fields

    def get_read_by(self, obj: Message) -> list[dict]:
        return [
            {"user_id": str(rs.user_id), "read_at": rs.read_at.isoformat()}
            for rs in obj.read_statuses.all()
        ]


class ConversationSerializer(serializers.ModelSerializer):
    participants = ParticipantSerializer(many=True, read_only=True)
    unread_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ("id", "job_id", "booking_id", "title", "participants", "last_message", "unread_count", "created_at", "updated_at")

    def get_unread_count(self, obj: Conversation) -> int:
        user = self.context.get("request").user if self.context.get("request") else None
        if not user:
            return 0
        return obj.messages.exclude(sender=user).exclude(read_statuses__user=user).count()

    def get_last_message(self, obj: Conversation) -> dict | None:
        msg = obj.messages.order_by("-created_at").first()
        if not msg:
            return None
        return {
            "id": str(msg.id),
            "sender_id": str(msg.sender_id),
            "body": msg.body,
            "created_at": msg.created_at.isoformat(),
        }


class ConversationCreateSerializer(serializers.Serializer):
    recipient_id = serializers.UUIDField()
    job_id = serializers.UUIDField(required=False, allow_null=True)
    booking_id = serializers.UUIDField(required=False, allow_null=True)
    title = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class MessageCreateSerializer(serializers.Serializer):
    body = serializers.CharField(required=False, allow_blank=True, default="")
    attachment = serializers.FileField(required=False, allow_null=True)

    def validate_attachment(self, value):
        if value is not None:
            validate_document_file(value)
        return value
