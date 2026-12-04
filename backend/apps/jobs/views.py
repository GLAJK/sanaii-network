"""Job CRUD, AI classification preview, image upload, and lifecycle transition views."""
from django.db.models import Q
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.ai_integration.services import classify_job_text
from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsActiveNonSuspended, IsCustomerOrCompany, get_sub_admin_category_id
from apps.common.throttling import AIRateThrottle
from apps.common.validators import validate_image_file

from .models import Job, JobCreatorType, JobStatus
from .serializers import (
    JobClassifyPreviewSerializer,
    JobCreateSerializer,
    JobImageSerializer,
    JobSerializer,
    JobUpdateSerializer,
)
from .services import add_job_images, create_job, transition_job_status, update_job


def _visible_jobs_queryset(user):
    qs = Job.objects.select_related("owner", "category", "subcategory").prefetch_related("images")
    if user.role == UserRole.MAIN_ADMIN:
        return qs
    if user.role == UserRole.SUB_ADMIN:
        cat_id = get_sub_admin_category_id(user)
        return qs.filter(category_id=cat_id) if cat_id else qs.none()
    if user.role == UserRole.CRAFTSMAN:
        # Craftsmen can discover open/matching jobs (excluding drafts/cancelled/closed unless involved)
        return qs.filter(status__in=[JobStatus.OPEN, JobStatus.MATCHING])
    # Customers and Companies see their own jobs (and never another company's private/draft requests)
    return qs.filter(owner=user)


class JobListCreateView(APIView):
    permission_classes = [IsActiveNonSuspended]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCustomerOrCompany()]
        return [IsActiveNonSuspended()]

    @extend_schema(tags=["Jobs"], responses=JobSerializer(many=True), summary="List jobs visible to current user")
    def get(self, request):
        qs = _visible_jobs_queryset(request.user)
        params = request.query_params
        if params.get("category"):
            qs = qs.filter(category__slug=params["category"])
        if params.get("subcategory"):
            qs = qs.filter(subcategory__slug=params["subcategory"])
        if params.get("city"):
            qs = qs.filter(city__iexact=params["city"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("creator_type") in (JobCreatorType.CUSTOMER, JobCreatorType.COMPANY):
            qs = qs.filter(creator_type=params["creator_type"])
        if params.get("q"):
            qs = qs.filter(Q(title__icontains=params["q"]) | Q(description__icontains=params["q"]))

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(JobSerializer(page, many=True).data)

    @extend_schema(tags=["Jobs"], request=JobCreateSerializer, responses=JobSerializer, summary="Create a job or workforce request")
    def post(self, request):
        serializer = JobCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = create_job(owner=request.user, data=serializer.validated_data)
        return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)


class JobDetailView(APIView):
    permission_classes = [IsActiveNonSuspended]

    def _get_job_for_read(self, request, id) -> Job:
        job = generics.get_object_or_404(
            Job.objects.select_related("owner", "category", "subcategory").prefetch_related("images"),
            id=id,
        )
        user = request.user
        if user.role == UserRole.MAIN_ADMIN:
            return job
        if user.role == UserRole.SUB_ADMIN:
            if job.category_id != get_sub_admin_category_id(user):
                raise PermissionDenied("You may only access jobs in your assigned trade.")
            return job
        if job.owner_id == user.id:
            return job
        if user.role == UserRole.CRAFTSMAN:
            if job.status in (JobStatus.OPEN, JobStatus.MATCHING):
                return job
            # Also allow if craftsman quoted or is booked on the job
            if job.quotes.filter(craftsman__user=user).exists() or job.bookings.filter(craftsman__user=user).exists():
                return job
        raise PermissionDenied("You do not have permission to view this job.")

    @extend_schema(tags=["Jobs"], responses=JobSerializer, summary="Get job details")
    def get(self, request, id):
        job = self._get_job_for_read(request, id)
        return Response(JobSerializer(job).data)

    @extend_schema(tags=["Jobs"], request=JobUpdateSerializer, responses=JobSerializer, summary="Update or manually reclassify own job")
    def patch(self, request, id):
        job = generics.get_object_or_404(Job, id=id)
        serializer = JobUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = update_job(job=job, actor=request.user, data=serializer.validated_data)
        return Response(JobSerializer(updated).data)


class JobCloseView(APIView):
    permission_classes = [IsCustomerOrCompany]

    @extend_schema(tags=["Jobs"], request=None, responses=JobSerializer, summary="Close own job")
    def post(self, request, id):
        job = generics.get_object_or_404(Job, id=id)
        if job.owner_id != request.user.id:
            raise PermissionDenied("Only the job owner can close this job.")
        transition_job_status(job, JobStatus.CLOSED)
        return Response(JobSerializer(job).data)


class JobCancelView(APIView):
    permission_classes = [IsCustomerOrCompany]

    @extend_schema(tags=["Jobs"], request=None, responses=JobSerializer, summary="Cancel own job")
    def post(self, request, id):
        job = generics.get_object_or_404(Job, id=id)
        if job.owner_id != request.user.id:
            raise PermissionDenied("Only the job owner can cancel this job.")
        transition_job_status(job, JobStatus.CANCELLED)
        return Response(JobSerializer(job).data)


class JobImagesUploadView(APIView):
    permission_classes = [IsCustomerOrCompany]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=["Jobs"], request=OpenApiTypes.OBJECT, responses={201: JobImageSerializer(many=True)}, summary="Upload photos to own job")
    def post(self, request, id):
        job = generics.get_object_or_404(Job, id=id)
        if job.owner_id != request.user.id:
            raise PermissionDenied("Only the job owner can upload images to this job.")
        if job.status in (JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.CLOSED):
            raise ValidationError({"status": f"Cannot upload images to a job in '{job.status}' status."})
        files = request.FILES.getlist("images") or ([request.FILES["image"]] if "image" in request.FILES else [])
        if not files:
            raise ValidationError({"images": "Provide at least one image file."})
        for f in files:
            validate_image_file(f)
            ser = JobImageSerializer(data={"image": f})
            ser.is_valid(raise_exception=True)
        created = add_job_images(job=job, actor=request.user, files=files)
        return Response({"images": JobImageSerializer(created, many=True).data}, status=status.HTTP_201_CREATED)


class JobClassifyPreviewView(APIView):
    permission_classes = [IsActiveNonSuspended]
    throttle_classes = [AIRateThrottle]

    @extend_schema(tags=["Jobs", "AI"], request=JobClassifyPreviewSerializer, responses={200: OpenApiTypes.OBJECT}, summary="Classify Arabic/dialect job text via AI service")
    def post(self, request):
        serializer = JobClassifyPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(classify_job_text(serializer.validated_data["text"]))
