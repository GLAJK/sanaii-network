from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.models import Booking
from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsCustomerOrCompany
from apps.profiles.models import CraftsmanProfile

from .models import Review, ReviewModerationStatus
from .serializers import ReviewCreateSerializer, ReviewSerializer
from .services import get_craftsman_reviews_summary, submit_review


class BookingReviewCreateView(APIView):
    permission_classes = [IsCustomerOrCompany]

    @extend_schema(tags=["Reviews"], request=ReviewCreateSerializer, responses=ReviewSerializer, summary="Submit a review for a completed booking")
    def post(self, request, id):
        booking = generics.get_object_or_404(Booking.objects.select_related("craftsman", "craftsman__user"), id=id)
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = submit_review(
            booking=booking,
            reviewer=request.user,
            rating=serializer.validated_data["rating"],
            text=serializer.validated_data["text"],
        )
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class CraftsmanReviewsListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = ReviewSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()
        craftsman = generics.get_object_or_404(CraftsmanProfile, id=self.kwargs["id"])
        return Review.objects.filter(
            craftsman=craftsman,
            moderation_status=ReviewModerationStatus.PUBLISHED,
        )

    @extend_schema(tags=["Reviews"], summary="List published reviews for a craftsman")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class CraftsmanReviewsSummaryView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(tags=["Reviews", "AI"], responses={200: OpenApiTypes.OBJECT}, summary="Get AI-generated summary of genuine published reviews")
    def get(self, request, id):
        craftsman = generics.get_object_or_404(CraftsmanProfile, id=id)
        return Response(get_craftsman_reviews_summary(craftsman))
