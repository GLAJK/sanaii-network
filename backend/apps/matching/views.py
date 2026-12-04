"""Matching and price estimation API views."""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.common.permissions import IsActiveNonSuspended, IsCompany, IsCustomerOrCompany
from apps.common.throttling import AIRateThrottle
from apps.jobs.models import Job, JobCreatorType

from .serializers import PriceEstimateRequestSerializer
from .services import estimate_price_for_request, find_company_team_for_job, find_matches_for_job


class JobMatchesView(APIView):
    permission_classes = [IsCustomerOrCompany]
    throttle_classes = [AIRateThrottle]

    @extend_schema(
        tags=["Matching"],
        responses={200: OpenApiTypes.OBJECT},
        summary="Get AI-ranked craftsman matches for a job",
        parameters=[
            OpenApiParameter("top_n", int, default=10),
            OpenApiParameter("max_distance_km", str, default="60"),
        ],
    )
    def get(self, request, id):
        job = generics.get_object_or_404(Job.objects.select_related("category", "subcategory"), id=id)
        if job.owner_id != request.user.id:
            raise PermissionDenied("Only the job owner can view AI candidate matches for this job.")

        try:
            top_n = min(50, max(1, int(request.query_params.get("top_n", 10))))
            max_dist_raw = request.query_params.get("max_distance_km", "60")
            if str(max_dist_raw).lower() in ("none", "null", ""):
                max_dist = None
            else:
                max_dist = float(max_dist_raw)
                if max_dist <= 0:
                    raise ValidationError({"max_distance_km": "Must be positive."})
        except ValueError as exc:
            raise ValidationError({"query": "top_n and max_distance_km must be valid numbers."}) from exc
        return Response(find_matches_for_job(job=job, top_n=top_n, max_distance_km=max_dist))


class CompanyTeamMatchView(APIView):
    permission_classes = [IsCompany]
    throttle_classes = [AIRateThrottle]

    @extend_schema(tags=["Matching"], request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT}, summary="Match verified craftsmen for a company workforce request")
    def post(self, request, id):
        job = generics.get_object_or_404(Job.objects.select_related("category", "subcategory"), id=id)
        if job.owner_id != request.user.id and request.user.role != UserRole.MAIN_ADMIN:
            raise PermissionDenied("Only the owning company can run team matching for this request.")
        if job.creator_type != JobCreatorType.COMPANY:
            raise PermissionDenied("Team matching is only available for company workforce requests.")
        try:
            top_n = min(50, max(1, int(request.data.get("top_n", 20))))
        except (TypeError, ValueError) as exc:
            raise ValidationError({"top_n": "top_n must be a valid integer."}) from exc
        return Response(find_company_team_for_job(job=job, top_n=top_n))


class EstimatePriceView(APIView):
    permission_classes = [IsActiveNonSuspended]
    throttle_classes = [AIRateThrottle]

    @extend_schema(tags=["Matching", "AI"], request=PriceEstimateRequestSerializer, responses={200: OpenApiTypes.OBJECT}, summary="Estimate informational EGP price range")
    def post(self, request):
        serializer = PriceEstimateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(estimate_price_for_request(serializer.validated_data))
