"""Craftsman national-ID verification and company verification API views."""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.common.permissions import (
    IsActiveNonSuspended,
    IsCompany,
    IsCraftsman,
    get_sub_admin_category_id,
)
from apps.common.throttling import VerificationRateThrottle
from apps.profiles.services import get_or_init_profile

from .models import CompanyVerification, CraftsmanApplication
from .serializers import (
    ApplicationDocumentSerializer,
    CompanyVerificationCreateSerializer,
    CompanyVerificationSerializer,
    CraftsmanApplicationCreateSerializer,
    CraftsmanApplicationSerializer,
)
from .services import (
    attach_application_document,
    submit_company_verification,
    submit_craftsman_application,
)


class CraftsmanApplicationCreateView(APIView):
    permission_classes = [IsCraftsman]
    throttle_classes = [VerificationRateThrottle]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @extend_schema(
        tags=["Verification"],
        request=CraftsmanApplicationCreateSerializer,
        responses=CraftsmanApplicationSerializer,
        summary="Submit craftsman verification application with optional ID card image",
    )
    def post(self, request):
        serializer = CraftsmanApplicationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        craftsman = get_or_init_profile(request.user)
        app = submit_craftsman_application(
            craftsman=craftsman,
            data=serializer.validated_data,
            id_image_file=request.FILES.get("id_image"),
        )
        return Response(CraftsmanApplicationSerializer(app).data, status=status.HTTP_201_CREATED)


class MyCraftsmanApplicationsView(generics.ListAPIView):
    permission_classes = [IsCraftsman]
    serializer_class = CraftsmanApplicationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CraftsmanApplication.objects.none()
        craftsman = get_or_init_profile(self.request.user)
        return (
            CraftsmanApplication.objects.filter(craftsman=craftsman)
            .select_related("category", "subcategory", "craftsman")
            .prefetch_related("documents")
        )

    @extend_schema(tags=["Verification"], summary="List my craftsman verification applications")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class CraftsmanApplicationDetailView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Verification"], responses=CraftsmanApplicationSerializer, summary="Get craftsman application details")
    def get(self, request, id):
        app = generics.get_object_or_404(
            CraftsmanApplication.objects.select_related("craftsman", "category", "subcategory").prefetch_related("documents"),
            id=id,
        )
        user = request.user
        if user.role == UserRole.MAIN_ADMIN:
            pass
        elif user.role == UserRole.SUB_ADMIN:
            if app.category_id != get_sub_admin_category_id(user):
                raise PermissionDenied("You may only view applications for your assigned trade.")
        elif app.craftsman.user_id == user.id:
            pass
        else:
            raise PermissionDenied("You do not have permission to view this application.")
        return Response(CraftsmanApplicationSerializer(app).data)


class CraftsmanApplicationDocumentsUploadView(APIView):
    permission_classes = [IsCraftsman]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=["Verification"], request=OpenApiTypes.OBJECT, responses={201: ApplicationDocumentSerializer}, summary="Upload supporting document to application")
    def post(self, request, id):
        app = generics.get_object_or_404(CraftsmanApplication.objects.select_related("craftsman"), id=id)
        doc_file = request.FILES.get("file")
        if not doc_file:
            raise ValidationError({"file": "Supporting document file is required."})
        ser = ApplicationDocumentSerializer(
            data={
                "document_type": request.data.get("document_type", "proof_of_experience"),
                "file": doc_file,
                "notes": request.data.get("notes", ""),
            }
        )
        ser.is_valid(raise_exception=True)
        doc = attach_application_document(
            application=app,
            actor=request.user,
            document_type=ser.validated_data["document_type"],
            file=ser.validated_data["file"],
            notes=ser.validated_data.get("notes", ""),
        )
        return Response(ApplicationDocumentSerializer(doc).data, status=status.HTTP_201_CREATED)


class CompanyVerificationListCreateView(APIView):
    permission_classes = [IsCompany]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @extend_schema(
        tags=["Verification", "Companies"],
        request=CompanyVerificationCreateSerializer,
        responses=CompanyVerificationSerializer,
        summary="Submit company verification documents",
    )
    def post(self, request):
        serializer = CompanyVerificationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        company = get_or_init_profile(request.user)

        docs: list[tuple[str, object]] = []
        for field_name in ("commercial_register", "tax_card", "document"):
            if field_name in request.FILES:
                doc_type = request.data.get("document_type", field_name) if field_name == "document" else field_name
                docs.append((doc_type, request.FILES[field_name]))

        verification = submit_company_verification(
            company=company,
            business_registration_number=serializer.validated_data["business_registration_number"],
            tax_card_number=serializer.validated_data.get("tax_card_number", ""),
            notes=serializer.validated_data.get("notes", ""),
            documents=docs,
        )
        return Response(CompanyVerificationSerializer(verification).data, status=status.HTTP_201_CREATED)


class MyCompanyVerificationsView(generics.ListAPIView):
    permission_classes = [IsCompany]
    serializer_class = CompanyVerificationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CompanyVerification.objects.none()
        company = get_or_init_profile(self.request.user)
        return CompanyVerification.objects.filter(company=company).prefetch_related("documents")

    @extend_schema(tags=["Verification", "Companies"], summary="List my company verification submissions")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
