"""Real-time conversation, participant, message, and read-receipt models."""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedUUIDModel
from apps.common.validators import validate_document_file


class Conversation(TimeStampedUUIDModel):
    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    title = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "messaging_conversation"
        ordering = ("-updated_at",)


class ConversationParticipant(TimeStampedUUIDModel):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="participants",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversation_memberships",
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    last_read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "messaging_conversation_participant"
        constraints = [
            models.UniqueConstraint(fields=["conversation", "user"], name="uniq_conversation_participant"),
        ]


class Message(TimeStampedUUIDModel):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
    )
    body = models.TextField()
    attachment = models.FileField(
        upload_to="messaging/attachments/",
        validators=[validate_document_file],
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "messaging_message"
        ordering = ("created_at",)
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
        ]


class MessageReadStatus(TimeStampedUUIDModel):
    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name="read_statuses",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_reads",
    )
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "messaging_message_read_status"
        constraints = [
            models.UniqueConstraint(fields=["message", "user"], name="uniq_message_read_user"),
        ]
