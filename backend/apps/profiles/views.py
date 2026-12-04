"""Views for profile management, craftsman discovery, map data, and AI profile assistant."""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.common.permissions import IsActiveNonSuspended, IsCraftsman
from apps.common.throttling import AIRateThrottle
from apps.common.validators import validate_image_file
from apps.companies.serializers import CompanyPrivateProfileSerializer

from .models import CraftsmanServiceArea
from .selectors import filter_craftsmen, public_craftsman_queryset
from .serializers import (
    CraftsmanPrivateProfileSerializer,
    CraftsmanPublicSerializer,
    CraftsmanServiceAreaSerializer,
    CustomerProfileSerializer,
    ProfileAssistantRequestSerializer,
)
from .services import (
    add_service_area,
    get_or_init_profile,
    recalculate_craftsman_completeness,
    request_profile_assistant,
    update_company_profile,
    update_craftsman_profile,
    update_customer_profile,
)


def _get_serializer_for_user(user):
    if user.role == UserRole.CUSTOMER:
        return CustomerProfileSerializer
    if user.role == UserRole.CRAFTSMAN:
        return CraftsmanPrivateProfileSerializer
    if user.role == UserRole.COMPANY:
        return CompanyPrivateProfileSerializer
    return None


class MyProfileView(APIView):
    """Retrieve or update the authenticated user's role-specific profile."""

    permission_classes = [IsActiveNonSuspended]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(tags=["Profiles"], responses={200: OpenApiTypes.OBJECT}, summary="Get current user's role-specific profile")
    def get(self, request):
        profile = get_or_init_profile(request.user)
        serializer_cls = _get_serializer_for_user(request.user)
        if not profile or not serializer_cls:
            return Response(
                {
                    "role": request.user.role,
                    "email": request.user.email,
                    "trade_category": (
                        request.user.sub_admin_scope.category.slug
                        if hasattr(request.user, "sub_admin_scope")
                        else None
                    ),
                }
            )
        return Response(serializer_cls(profile).data)

    @extend_schema(tags=["Profiles"], request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT}, summary="Update current user's role-specific profile")
    def patch(self, request):
        serializer_cls = _get_serializer_for_user(request.user)
        if not serializer_cls:
            raise PermissionDenied("Administrative profiles cannot be modified via /profiles/me.")

        for f in request.FILES.values():
            validate_image_file(f)
        profile = get_or_init_profile(request.user)
        serializer = serializer_cls(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        validated = dict(serializer.validated_data)

        if request.user.role == UserRole.CUSTOMER:
            updated = update_customer_profile(request.user, validated)
        elif request.user.role == UserRole.CRAFTSMAN:
            updated = update_craftsman_profile(request.user, validated)
        else:
            updated = update_company_profile(request.user, validated)
        return Response(serializer_cls(updated).data)


class CraftsmanDiscoveryListView(generics.ListAPIView):
    """Search and filter craftsmen for customers and companies."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = CraftsmanPublicSerializer

    def get_queryset(self):
        return filter_craftsmen(self.request.query_params)

    @extend_schema(
        tags=["Discovery"],
        summary="Search and filter public craftsman profiles",
        parameters=[
            OpenApiParameter("category", str, description="Category slug (e.g. plumbing)"),
            OpenApiParameter("subcategory", str, description="Subcategory slug (e.g. heater)"),
            OpenApiParameter("city", str),
            OpenApiParameter("district", str),
            OpenApiParameter("lat", float),
            OpenApiParameter("lon", float),
            OpenApiParameter("max_distance_km", float, default=60),
            OpenApiParameter("min_rating", float),
            OpenApiParameter("price_min", float),
            OpenApiParameter("price_max", float),
            OpenApiParameter("verified", bool),
            OpenApiParameter("available_now", bool),
            OpenApiParameter("min_experience", int),
            OpenApiParameter("skill", str),
            OpenApiParameter("q", str),
            OpenApiParameter("ordering", str),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class CraftsmanPublicDetailView(generics.RetrieveAPIView):
    """Public craftsman profile detail view."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = CraftsmanPublicSerializer
    lookup_field = "id"

    def get_queryset(self):
        return public_craftsman_queryset()

    @extend_schema(tags=["Discovery"], summary="Get public craftsman profile")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class CraftsmanMapDataView(APIView):
    """Return geo-coordinates of craftsman service areas for map visualization."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(tags=["Discovery"], responses={200: OpenApiTypes.OBJECT}, summary="Get craftsman service area coordinates for map display")
    def get(self, request):
        craftsmen = filter_craftsmen(request.query_params)
        points = []
        for c in craftsmen[:200]:
            areas = list(c.service_areas.all())
            if areas:
                for area in areas:
                    points.append(
                        {
                            "craftsman_id": str(c.id),
                            "full_name": c.full_name,
                            "category": c.category.slug if c.category else None,
                            "subcategory": c.subcategory.slug if c.subcategory else None,
                            "is_verified": c.is_verified,
                            "average_rating": float(c.average_rating),
                            "city": area.city,
                            "district": area.district,
                            "latitude": float(area.latitude),
                            "longitude": float(area.longitude),
                            "radius_km": area.radius_km,
                        }
                    )
            elif c.home_location is not None:
                points.append(
                    {
                        "craftsman_id": str(c.id),
                        "full_name": c.full_name,
                        "category": c.category.slug if c.category else None,
                        "subcategory": c.subcategory.slug if c.subcategory else None,
                        "is_verified": c.is_verified,
                        "average_rating": float(c.average_rating),
                        "city": c.home_location.city,
                        "district": c.home_location.district,
                        "latitude": float(c.home_location.latitude),
                        "longitude": float(c.home_location.longitude),
                        "radius_km": 15,
                    }
                )
        return Response({"results": points})


class MyServiceAreaListCreateView(APIView):
    permission_classes = [IsCraftsman]

    @extend_schema(tags=["Profiles"], responses=CraftsmanServiceAreaSerializer(many=True), summary="List my service areas")
    def get(self, request):
        profile = get_or_init_profile(request.user)
        return Response(CraftsmanServiceAreaSerializer(profile.service_areas.all(), many=True).data)

    @extend_schema(
        tags=["Profiles"],
        request=CraftsmanServiceAreaSerializer,
        responses={201: CraftsmanServiceAreaSerializer},
        summary="Add a craftsman service area",
    )
    def post(self, request):
        profile = get_or_init_profile(request.user)
        serializer = CraftsmanServiceAreaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        area = add_service_area(profile, serializer.validated_data)
        return Response(CraftsmanServiceAreaSerializer(area).data, status=status.HTTP_201_CREATED)


class MyServiceAreaDeleteView(APIView):
    permission_classes = [IsCraftsman]

    @extend_schema(tags=["Profiles"], responses={204: None}, summary="Delete a craftsman service area")
    def delete(self, request, id):
        profile = get_or_init_profile(request.user)
        area = generics.get_object_or_404(CraftsmanServiceArea, id=id, craftsman=profile)
        area.delete()
        recalculate_craftsman_completeness(profile)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyProfileAssistantView(APIView):
    """Generate draft headline, bio, skill suggestions, and completeness tips via AI service."""

    permission_classes = [IsCraftsman]
    throttle_classes = [AIRateThrottle]

    @extend_schema(
        tags=["Profiles"],
        request=ProfileAssistantRequestSerializer,
        responses={200: OpenApiTypes.OBJECT},
        summary="Run AI profile assistant (draft only, requires craftsman review before saving)",
    )
    def post(self, request):
        serializer = ProfileAssistantRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        profile = get_or_init_profile(request.user)
        result = request_profile_assistant(profile, use_llm=serializer.validated_data["use_llm"])
        return Response(result)
