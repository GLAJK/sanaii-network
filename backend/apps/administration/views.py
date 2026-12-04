"""Administration and trade-scoped Sub-Admin API views."""
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User, UserRole
from apps.accounts.serializers import UserSerializer
from apps.categories.models import Category, Subcategory
from apps.categories.serializers import CategorySerializer, SubcategorySerializer
from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsAdminOrSubAdmin, IsMainAdmin, get_sub_admin_category_id
from apps.moderation.models import AbuseReport
from apps.moderation.serializers import AbuseReportSerializer
from apps.reviews.models import Review, ReviewModerationStatus
from apps.reviews.serializers import ReviewSerializer
from apps.verification.models import CompanyVerification, CraftsmanApplication
from apps.verification.serializers import CompanyVerificationSerializer, CraftsmanApplicationSerializer
from apps.verification.services import decrypt_application_id_image

from .models import AuditLog
from .serializers import (
    AdminCategoryCreateSerializer,
    AdminCategoryUpdateSerializer,
    AdminDecisionSerializer,
    AdminSubcategoryCreateSerializer,
    AdminSubcategoryUpdateSerializer,
    AuditLogSerializer,
    ReportResolveSerializer,
    ReviewModerateSerializer,
    SubAdminCreateSerializer,
    UserSuspensionSerializer,
)
from .services import (
    create_sub_admin,
    decide_company_verification,
    decide_craftsman_application,
    get_client_ip,
    get_dashboard_stats,
    moderate_review,
    record_audit_log,
    resolve_abuse_report,
    set_user_suspension,
)


class AdminDashboardView(APIView):
    permission_classes = [IsAdminOrSubAdmin]

    @extend_schema(tags=["Admin"], responses={200: OpenApiTypes.OBJECT}, summary="Platform-wide (Main Admin) or trade-scoped (Sub-Admin) dashboard metrics")
    def get(self, request):
        return Response(get_dashboard_stats(request.user))


class AdminApplicationsListView(generics.ListAPIView):
    permission_classes = [IsAdminOrSubAdmin]
    serializer_class = CraftsmanApplicationSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CraftsmanApplication.objects.none()
        qs = CraftsmanApplication.objects.select_related("craftsman", "category", "subcategory").prefetch_related(
            "documents"
        )
        if self.request.user.role == UserRole.SUB_ADMIN:
            qs = qs.filter(category_id=get_sub_admin_category_id(self.request.user))
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    @extend_schema(tags=["Admin"], summary="List craftsman verification applications (scoped for Sub-Admin)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AdminApplicationActionView(APIView):
    permission_classes = [IsAdminOrSubAdmin]
    decision: str = ""

    def post(self, request, id):
        app = generics.get_object_or_404(CraftsmanApplication, id=id)
        serializer = AdminDecisionSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        updated = decide_craftsman_application(
            application=app,
            actor=request.user,
            decision=self.decision,
            notes=serializer.validated_data["notes"],
            ip_address=get_client_ip(request),
        )
        return Response(CraftsmanApplicationSerializer(updated).data)


class AdminApplicationApproveView(AdminApplicationActionView):
    decision = "approve"

    @extend_schema(tags=["Admin"], request=AdminDecisionSerializer, responses=CraftsmanApplicationSerializer, summary="Approve craftsman application")
    def post(self, request, id):
        return super().post(request, id)


class AdminApplicationRejectView(AdminApplicationActionView):
    decision = "reject"

    @extend_schema(tags=["Admin"], request=AdminDecisionSerializer, responses=CraftsmanApplicationSerializer, summary="Reject craftsman application")
    def post(self, request, id):
        return super().post(request, id)


class AdminApplicationRequestDocsView(AdminApplicationActionView):
    decision = "request_documents"

    @extend_schema(tags=["Admin"], request=AdminDecisionSerializer, responses=CraftsmanApplicationSerializer, summary="Request more documents for craftsman application")
    def post(self, request, id):
        return super().post(request, id)


class AdminApplicationIdDocumentView(APIView):
    permission_classes = [IsAdminOrSubAdmin]

    @extend_schema(tags=["Admin"], responses={200: OpenApiTypes.BINARY}, summary="Securely decrypt and view applicant national ID image (admin/sub-admin only)")
    def get(self, request, id):
        app = generics.get_object_or_404(CraftsmanApplication, id=id)
        raw_bytes = decrypt_application_id_image(application=app, actor=request.user)
        record_audit_log(
            actor=request.user,
            action="viewed_encrypted_national_id_image",
            target_type="craftsman_application",
            target_id=app.id,
            trade_category=app.category,
            ip_address=get_client_ip(request),
        )
        resp = HttpResponse(raw_bytes, content_type="application/octet-stream")
        resp["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        resp["Pragma"] = "no-cache"
        return resp


class AdminCompanyVerificationsListView(generics.ListAPIView):
    permission_classes = [IsMainAdmin]
    serializer_class = CompanyVerificationSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        qs = CompanyVerification.objects.select_related("company").prefetch_related("documents")
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(tags=["Admin"], summary="List company verification requests (Main Admin only)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AdminCompanyVerificationActionView(APIView):
    permission_classes = [IsMainAdmin]
    decision: str = ""

    def post(self, request, id):
        verification = generics.get_object_or_404(CompanyVerification, id=id)
        serializer = AdminDecisionSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        updated = decide_company_verification(
            verification=verification,
            actor=request.user,
            decision=self.decision,
            notes=serializer.validated_data["notes"],
            ip_address=get_client_ip(request),
        )
        return Response(CompanyVerificationSerializer(updated).data)


class AdminCompanyVerificationApproveView(AdminCompanyVerificationActionView):
    decision = "approve"

    @extend_schema(tags=["Admin"], request=AdminDecisionSerializer, responses=CompanyVerificationSerializer, summary="Approve company verification")
    def post(self, request, id):
        return super().post(request, id)


class AdminCompanyVerificationRejectView(AdminCompanyVerificationActionView):
    decision = "reject"

    @extend_schema(tags=["Admin"], request=AdminDecisionSerializer, responses=CompanyVerificationSerializer, summary="Reject company verification")
    def post(self, request, id):
        return super().post(request, id)


class AdminCompanyVerificationRequestDocsView(AdminCompanyVerificationActionView):
    decision = "request_documents"

    @extend_schema(tags=["Admin"], request=AdminDecisionSerializer, responses=CompanyVerificationSerializer, summary="Request more documents for company verification")
    def post(self, request, id):
        return super().post(request, id)


class AdminReportsListView(generics.ListAPIView):
    permission_classes = [IsAdminOrSubAdmin]
    serializer_class = AbuseReportSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AbuseReport.objects.none()
        qs = AbuseReport.objects.select_related("trade_category", "reporter")
        if self.request.user.role == UserRole.SUB_ADMIN:
            qs = qs.filter(trade_category_id=get_sub_admin_category_id(self.request.user))
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(tags=["Admin"], summary="List abuse reports (scoped for Sub-Admin)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AdminReportResolveView(APIView):
    permission_classes = [IsAdminOrSubAdmin]

    @extend_schema(tags=["Admin"], request=ReportResolveSerializer, responses=AbuseReportSerializer, summary="Resolve or dismiss an abuse report")
    def post(self, request, id):
        report = generics.get_object_or_404(AbuseReport, id=id)
        serializer = ReportResolveSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        updated = resolve_abuse_report(
            report=report,
            actor=request.user,
            status_choice=serializer.validated_data["status"],
            resolution_note=serializer.validated_data["resolution_note"],
            ip_address=get_client_ip(request),
        )
        return Response(AbuseReportSerializer(updated).data)


class AdminPendingReviewsListView(generics.ListAPIView):
    permission_classes = [IsAdminOrSubAdmin]
    serializer_class = ReviewSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()
        qs = Review.objects.filter(
            moderation_status__in=[ReviewModerationStatus.PENDING_MODERATION, ReviewModerationStatus.HIDDEN]
        ).select_related("craftsman", "craftsman__category", "reviewer", "booking")
        if self.request.user.role == UserRole.SUB_ADMIN:
            qs = qs.filter(craftsman__category_id=get_sub_admin_category_id(self.request.user))
        return qs

    @extend_schema(tags=["Admin"], summary="List reviews pending or hidden for moderation")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AdminReviewModerateView(APIView):
    permission_classes = [IsAdminOrSubAdmin]

    @extend_schema(tags=["Admin"], request=ReviewModerateSerializer, responses=ReviewSerializer, summary="Moderate a flagged review")
    def post(self, request, id):
        review = generics.get_object_or_404(Review.objects.select_related("craftsman", "craftsman__category"), id=id)
        serializer = ReviewModerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = moderate_review(
            review=review,
            actor=request.user,
            action=serializer.validated_data["action"],
            note=serializer.validated_data["note"],
            ip_address=get_client_ip(request),
        )
        return Response(ReviewSerializer(updated).data)


class AdminCategoryListCreateView(APIView):
    permission_classes = [IsMainAdmin]

    @extend_schema(tags=["Admin"], responses=CategorySerializer(many=True), summary="List all categories (including inactive)")
    def get(self, request):
        cats = Category.objects.prefetch_related("subcategories").order_by("sort_order", "slug")
        return Response(CategorySerializer(cats, many=True).data)

    @extend_schema(tags=["Admin"], request=AdminCategoryCreateSerializer, responses=CategorySerializer, summary="Create a trade category")
    def post(self, request):
        serializer = AdminCategoryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cat = serializer.save()
        record_audit_log(
            actor=request.user,
            action="category_created",
            target_type="category",
            target_id=cat.id,
            trade_category=cat,
            metadata={"slug": cat.slug},
            ip_address=get_client_ip(request),
        )
        return Response(CategorySerializer(cat).data, status=status.HTTP_201_CREATED)


class AdminCategoryUpdateView(APIView):
    permission_classes = [IsMainAdmin]

    @extend_schema(tags=["Admin"], request=AdminCategoryUpdateSerializer, responses=CategorySerializer, summary="Update category activation or Arabic display name")
    def patch(self, request, id):
        cat = generics.get_object_or_404(Category, id=id)
        serializer = AdminCategoryUpdateSerializer(cat, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        cat = serializer.save()
        record_audit_log(
            actor=request.user,
            action="category_updated",
            target_type="category",
            target_id=cat.id,
            trade_category=cat,
            metadata={"is_active": cat.is_active, "name_ar": cat.name_ar},
            ip_address=get_client_ip(request),
        )
        return Response(CategorySerializer(cat).data)


class AdminSubcategoryListCreateView(APIView):
    permission_classes = [IsMainAdmin]

    @extend_schema(tags=["Admin"], responses=SubcategorySerializer(many=True), summary="List all subcategories (including inactive)")
    def get(self, request):
        subs = Subcategory.objects.select_related("category").order_by("category__sort_order", "slug")
        return Response(SubcategorySerializer(subs, many=True).data)

    @extend_schema(tags=["Admin"], request=AdminSubcategoryCreateSerializer, responses=SubcategorySerializer, summary="Create a subcategory")
    def post(self, request):
        serializer = AdminSubcategoryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sub = serializer.save()
        record_audit_log(
            actor=request.user,
            action="subcategory_created",
            target_type="subcategory",
            target_id=sub.id,
            trade_category=sub.category,
            metadata={"slug": sub.slug, "is_ai_supported": sub.is_ai_supported},
            ip_address=get_client_ip(request),
        )
        return Response(SubcategorySerializer(sub).data, status=status.HTTP_201_CREATED)


class AdminSubcategoryUpdateView(APIView):
    permission_classes = [IsMainAdmin]

    @extend_schema(tags=["Admin"], request=AdminSubcategoryUpdateSerializer, responses=SubcategorySerializer, summary="Update subcategory activation or Arabic display name")
    def patch(self, request, id):
        sub = generics.get_object_or_404(Subcategory.objects.select_related("category"), id=id)
        serializer = AdminSubcategoryUpdateSerializer(sub, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        sub = serializer.save()
        record_audit_log(
            actor=request.user,
            action="subcategory_updated",
            target_type="subcategory",
            target_id=sub.id,
            trade_category=sub.category,
            metadata={"is_active": sub.is_active, "name_ar": sub.name_ar},
            ip_address=get_client_ip(request),
        )
        return Response(SubcategorySerializer(sub).data)


class AdminSubAdminListCreateView(APIView):
    permission_classes = [IsMainAdmin]

    @extend_schema(tags=["Admin"], responses=UserSerializer(many=True), summary="List Sub-Admin accounts")
    def get(self, request):
        qs = User.objects.filter(role=UserRole.SUB_ADMIN).select_related("sub_admin_scope__category")
        return Response(UserSerializer(qs, many=True).data)

    @extend_schema(tags=["Admin"], request=SubAdminCreateSerializer, responses=UserSerializer, summary="Create and assign a Sub-Admin to one trade")
    def post(self, request):
        serializer = SubAdminCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = create_sub_admin(
            actor=request.user,
            ip_address=get_client_ip(request),
            **serializer.validated_data,
        )
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class AdminUsersListView(generics.ListAPIView):
    permission_classes = [IsMainAdmin]
    serializer_class = UserSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        qs = User.objects.select_related("sub_admin_scope__category").order_by("-date_joined")
        if self.request.query_params.get("role"):
            qs = qs.filter(role=self.request.query_params["role"])
        if self.request.query_params.get("is_suspended") is not None:
            qs = qs.filter(is_suspended=str(self.request.query_params["is_suspended"]).lower() in ("true", "1"))
        return qs

    @extend_schema(tags=["Admin"], summary="List platform accounts (Main Admin only)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AdminUserSuspendView(APIView):
    permission_classes = [IsMainAdmin]

    @extend_schema(tags=["Admin"], request=UserSuspensionSerializer, responses=UserSerializer, summary="Suspend a user account")
    def post(self, request, id):
        target = generics.get_object_or_404(User, id=id)
        serializer = UserSuspensionSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        updated = set_user_suspension(
            actor=request.user,
            target_user=target,
            suspend=True,
            reason=serializer.validated_data["reason"],
            ip_address=get_client_ip(request),
        )
        return Response(UserSerializer(updated).data)


class AdminUserActivateView(APIView):
    permission_classes = [IsMainAdmin]

    @extend_schema(tags=["Admin"], request=None, responses=UserSerializer, summary="Activate / unsuspend a user account")
    def post(self, request, id):
        target = generics.get_object_or_404(User, id=id)
        updated = set_user_suspension(
            actor=request.user,
            target_user=target,
            suspend=False,
            ip_address=get_client_ip(request),
        )
        return Response(UserSerializer(updated).data)


class AdminAuditLogsListView(generics.ListAPIView):
    permission_classes = [IsAdminOrSubAdmin]
    serializer_class = AuditLogSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AuditLog.objects.none()
        qs = AuditLog.objects.select_related("actor", "trade_category")
        if self.request.user.role == UserRole.SUB_ADMIN:
            qs = qs.filter(trade_category_id=get_sub_admin_category_id(self.request.user))
        return qs

    @extend_schema(tags=["Admin"], summary="List audit logs (trade-scoped for Sub-Admin)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
