from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.bookings.models import Booking
from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsActiveNonSuspended
from apps.jobs.models import Job

from .models import Conversation
from .serializers import (
    ConversationCreateSerializer,
    ConversationSerializer,
    MessageCreateSerializer,
    MessageSerializer,
)
from .services import (
    assert_conversation_member,
    get_or_create_conversation,
    mark_conversation_read,
    send_message,
)


class ConversationListCreateView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Messaging"], responses=ConversationSerializer(many=True), summary="List my conversations")
    def get(self, request):
        qs = (
            Conversation.objects.filter(participants__user=request.user)
            .prefetch_related("participants__user", "messages")
            .distinct()
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        ser = ConversationSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(ser.data)

    @extend_schema(tags=["Messaging"], request=ConversationCreateSerializer, responses=ConversationSerializer, summary="Open or create a conversation")
    def post(self, request):
        serializer = ConversationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        recipient = generics.get_object_or_404(User, id=d["recipient_id"])
        job = generics.get_object_or_404(Job, id=d["job_id"]) if d.get("job_id") else None
        booking = generics.get_object_or_404(Booking, id=d["booking_id"]) if d.get("booking_id") else None
        conv = get_or_create_conversation(
            initiator=request.user,
            recipient=recipient,
            job=job,
            booking=booking,
            title=d.get("title", ""),
        )
        return Response(
            ConversationSerializer(conv, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationMessagesView(APIView):
    permission_classes = [IsActiveNonSuspended]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(tags=["Messaging"], responses=MessageSerializer(many=True), summary="Load conversation message history")
    def get(self, request, id):
        conv = generics.get_object_or_404(Conversation, id=id)
        assert_conversation_member(conv, request.user)
        qs = conv.messages.select_related("sender").prefetch_related("read_statuses")
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(MessageSerializer(page, many=True).data)

    @extend_schema(tags=["Messaging"], request=MessageCreateSerializer, responses=MessageSerializer, summary="Send a message in a conversation")
    def post(self, request, id):
        conv = generics.get_object_or_404(Conversation, id=id)
        serializer = MessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = send_message(
            conversation=conv,
            sender=request.user,
            body=serializer.validated_data.get("body", ""),
            attachment=serializer.validated_data.get("attachment"),
        )
        return Response(MessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class ConversationReadView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Messaging"], request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT}, summary="Mark messages in a conversation as read")
    def post(self, request, id):
        conv = generics.get_object_or_404(Conversation, id=id)
        count = mark_conversation_read(
            conversation=conv,
            user=request.user,
            message_id=request.data.get("message_id"),
        )
        return Response({"marked_read": count})
