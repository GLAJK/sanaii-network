from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.common.exceptions import InvalidStateTransitionError
from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsActiveNonSuspended, IsCustomerOrCompany, get_sub_admin_category_id
from apps.jobs.models import Job, JobCreatorType
from apps.profiles.models import CraftsmanProfile

from .models import Booking, BookingStatus
from .serializers import (
    BookingCancelSerializer,
    BookingCreateSerializer,
    BookingRescheduleSerializer,
    BookingSerializer,
    BookingUpdateSerializer,
)
from .services import (
    cancel_booking,
    complete_booking,
    confirm_booking,
    create_direct_booking,
    request_reschedule,
    start_booking,
)


def _booking_qs_for_user(user):
    qs = Booking.objects.select_related("job", "job__category", "client", "craftsman", "craftsman__user")
    if user.role == UserRole.MAIN_ADMIN:
        return qs
    if user.role == UserRole.SUB_ADMIN:
        cat_id = get_sub_admin_category_id(user)
        return qs.filter(job__category_id=cat_id) if cat_id else qs.none()
    return qs.filter(Q(client=user) | Q(craftsman__user=user))


class BookingListCreateView(APIView):
    permission_classes = [IsActiveNonSuspended]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCustomerOrCompany()]
        return [IsActiveNonSuspended()]

    @extend_schema(tags=["Bookings"], responses=BookingSerializer(many=True), summary="List my bookings")
    def get(self, request):
        qs = _booking_qs_for_user(request.user)
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(BookingSerializer(page, many=True).data)

    @extend_schema(tags=["Bookings"], request=BookingCreateSerializer, responses=BookingSerializer, summary="Create a direct hiring request")
    def post(self, request):
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        job = generics.get_object_or_404(Job, id=d["job_id"])
        craftsman = generics.get_object_or_404(CraftsmanProfile.objects.select_related("user"), id=d["craftsman_id"])
        booking = create_direct_booking(
            client=request.user,
            job=job,
            craftsman=craftsman,
            scheduled_date=d.get("scheduled_date"),
            start_time=d.get("start_time"),
            end_time=d.get("end_time"),
            notes=d.get("notes", ""),
        )
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class BookingDetailView(APIView):
    permission_classes = [IsActiveNonSuspended]

    def _get_booking(self, request, id):
        booking = generics.get_object_or_404(
            Booking.objects.select_related("job", "client", "craftsman", "craftsman__user"),
            id=id,
        )
        user = request.user
        if user.role == UserRole.MAIN_ADMIN:
            return booking
        if user.role == UserRole.SUB_ADMIN:
            if booking.job.category_id == get_sub_admin_category_id(user):
                return booking
            raise PermissionDenied("Cannot access bookings outside your trade.")
        if booking.client_id == user.id or booking.craftsman.user_id == user.id:
            return booking
        raise PermissionDenied("You are not a participant of this booking.")

    @extend_schema(tags=["Bookings"], responses=BookingSerializer, summary="Get booking details")
    def get(self, request, id):
        booking = self._get_booking(request, id)
        return Response(BookingSerializer(booking).data)

    @extend_schema(tags=["Bookings"], request=BookingUpdateSerializer, responses=BookingSerializer, summary="Update booking schedule details")
    def patch(self, request, id):
        booking = self._get_booking(request, id)
        if booking.client_id != request.user.id and booking.craftsman.user_id != request.user.id:
            raise PermissionDenied("Only participants can update booking schedule details.")
        if booking.status in (BookingStatus.COMPLETED, BookingStatus.CANCELLED):
            raise InvalidStateTransitionError(f"Cannot modify a booking in '{booking.status}' status.")
        serializer = BookingUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        for k, v in serializer.validated_data.items():
            setattr(booking, k, v)
        booking.save()
        return Response(BookingSerializer(booking).data)


class BookingConfirmView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Bookings"], request=None, responses=BookingSerializer, summary="Confirm booking or pending reschedule")
    def post(self, request, id):
        booking = generics.get_object_or_404(Booking.objects.select_related("craftsman", "job"), id=id)
        return Response(BookingSerializer(confirm_booking(booking=booking, actor=request.user)).data)


class BookingRescheduleView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Bookings"], request=BookingRescheduleSerializer, responses=BookingSerializer, summary="Request booking reschedule")
    def post(self, request, id):
        booking = generics.get_object_or_404(Booking.objects.select_related("craftsman", "job"), id=id)
        serializer = BookingRescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        updated = request_reschedule(
            booking=booking,
            actor=request.user,
            new_date=d["new_date"],
            new_start_time=d.get("new_start_time"),
            reason=d.get("reason", ""),
        )
        return Response(BookingSerializer(updated).data)


class BookingStartView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Bookings"], request=None, responses=BookingSerializer, summary="Mark booking in progress")
    def post(self, request, id):
        booking = generics.get_object_or_404(Booking.objects.select_related("craftsman", "job"), id=id)
        return Response(BookingSerializer(start_booking(booking=booking, actor=request.user)).data)


class BookingCompleteView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Bookings"], request=None, responses=BookingSerializer, summary="Confirm booking completion")
    def post(self, request, id):
        booking = generics.get_object_or_404(Booking.objects.select_related("craftsman", "job"), id=id)
        return Response(BookingSerializer(complete_booking(booking=booking, actor=request.user)).data)


class BookingCancelView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Bookings"], request=BookingCancelSerializer, responses=BookingSerializer, summary="Cancel booking")
    def post(self, request, id):
        booking = generics.get_object_or_404(Booking.objects.select_related("craftsman", "job"), id=id)
        serializer = BookingCancelSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        return Response(
            BookingSerializer(
                cancel_booking(booking=booking, actor=request.user, reason=serializer.validated_data["reason"])
            ).data
        )


class JobAssignmentsListView(APIView):
    """List workforce assignments (bookings) for a company job request."""

    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Bookings", "Companies"], responses=BookingSerializer(many=True), summary="List workforce assignments for a job")
    def get(self, request, id):
        job = generics.get_object_or_404(Job, id=id)
        if job.owner_id != request.user.id and request.user.role != UserRole.MAIN_ADMIN:
            raise PermissionDenied("Only the owning company can view workforce assignments.")
        if job.creator_type != JobCreatorType.COMPANY:
            raise PermissionDenied("Assignments endpoint is for company workforce requests.")
        qs = job.bookings.select_related("craftsman", "craftsman__user", "client", "job")
        return Response({"workers_needed": job.workers_needed, "assignments": BookingSerializer(qs, many=True).data})
