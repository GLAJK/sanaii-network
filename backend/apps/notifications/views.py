from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsActiveNonSuspended

from .models import Notification
from .serializers import NotificationSerializer
from .services import mark_all_notifications_read, mark_notification_read


class NotificationListView(generics.ListAPIView):
    permission_classes = [IsActiveNonSuspended]
    serializer_class = NotificationSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        qs = Notification.objects.filter(recipient=self.request.user)
        is_read = self.request.query_params.get("is_read")
        if is_read is not None:
            qs = qs.filter(is_read=str(is_read).lower() in ("true", "1"))
        return qs

    @extend_schema(tags=["Notifications"], summary="List user notifications")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class NotificationUnreadCountView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Notifications"], responses={200: OpenApiTypes.OBJECT}, summary="Get unread notification count")
    def get(self, request):
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return Response({"unread_count": count})


class NotificationMarkReadView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Notifications"], request=None, responses=NotificationSerializer, summary="Mark one notification as read")
    def post(self, request, id):
        notif = generics.get_object_or_404(Notification, id=id, recipient=request.user)
        mark_notification_read(notification=notif)
        return Response(NotificationSerializer(notif).data)


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Notifications"], request=None, responses={200: OpenApiTypes.OBJECT}, summary="Mark all notifications as read")
    def post(self, request):
        updated = mark_all_notifications_read(user=request.user)
        return Response({"marked_read": updated})
