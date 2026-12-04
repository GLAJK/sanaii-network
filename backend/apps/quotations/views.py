from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.bookings.serializers import BookingSerializer
from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsActiveNonSuspended, IsCraftsman, IsCustomerOrCompany
from apps.jobs.models import Job
from apps.profiles.services import get_or_init_profile

from .models import Quote
from .serializers import QuoteAcceptSerializer, QuoteCreateSerializer, QuoteSerializer
from .services import accept_quote, reject_quote, submit_quote, withdraw_quote


class JobQuotesListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCraftsman()]
        return [IsActiveNonSuspended()]

    @extend_schema(tags=["Quotes"], responses=QuoteSerializer(many=True), summary="List quotes for a job")
    def get(self, request, id):
        job = generics.get_object_or_404(Job, id=id)
        user = request.user
        qs = Quote.objects.filter(job=job).select_related("job", "craftsman", "craftsman__user")
        if user.role == UserRole.MAIN_ADMIN or job.owner_id == user.id:
            pass
        elif user.role == UserRole.CRAFTSMAN:
            qs = qs.filter(craftsman__user=user)
        else:
            raise PermissionDenied("You do not have permission to view quotes for this job.")

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(QuoteSerializer(page, many=True).data)

    @extend_schema(tags=["Quotes"], request=QuoteCreateSerializer, responses=QuoteSerializer, summary="Submit a quotation for an open job")
    def post(self, request, id):
        job = generics.get_object_or_404(Job, id=id)
        craftsman = get_or_init_profile(request.user)
        serializer = QuoteCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quote = submit_quote(job=job, craftsman=craftsman, data=serializer.validated_data)
        return Response(QuoteSerializer(quote).data, status=status.HTTP_201_CREATED)


class QuoteDetailView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Quotes"], responses=QuoteSerializer, summary="Get quotation details")
    def get(self, request, id):
        quote = generics.get_object_or_404(
            Quote.objects.select_related("job", "craftsman", "craftsman__user"),
            id=id,
        )
        if (
            request.user.role != UserRole.MAIN_ADMIN
            and quote.job.owner_id != request.user.id
            and quote.craftsman.user_id != request.user.id
        ):
            raise PermissionDenied("You do not have permission to view this quotation.")
        return Response(QuoteSerializer(quote).data)


class QuoteAcceptView(APIView):
    permission_classes = [IsCustomerOrCompany]

    @extend_schema(tags=["Quotes"], request=QuoteAcceptSerializer, responses={200: OpenApiTypes.OBJECT}, summary="Accept quotation and create booking")
    def post(self, request, id):
        quote = generics.get_object_or_404(Quote, id=id)
        serializer = QuoteAcceptSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        accepted, booking = accept_quote(
            quote=quote,
            actor=request.user,
            scheduled_date=serializer.validated_data.get("scheduled_date"),
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(
            {
                "quote": QuoteSerializer(accepted).data,
                "booking": BookingSerializer(booking).data,
            }
        )


class QuoteRejectView(APIView):
    permission_classes = [IsCustomerOrCompany]

    @extend_schema(tags=["Quotes"], request=None, responses=QuoteSerializer, summary="Reject quotation")
    def post(self, request, id):
        quote = generics.get_object_or_404(Quote, id=id)
        rejected = reject_quote(quote=quote, actor=request.user)
        return Response(QuoteSerializer(rejected).data)


class QuoteWithdrawView(APIView):
    permission_classes = [IsCraftsman]

    @extend_schema(tags=["Quotes"], request=None, responses=QuoteSerializer, summary="Withdraw own quotation")
    def post(self, request, id):
        quote = generics.get_object_or_404(Quote, id=id)
        withdrawn = withdraw_quote(quote=quote, actor=request.user)
        return Response(QuoteSerializer(withdrawn).data)
