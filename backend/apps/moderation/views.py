from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import StandardResultsSetPagination
from apps.common.permissions import IsActiveNonSuspended

from .models import AbuseReport
from .serializers import AbuseReportCreateSerializer, AbuseReportSerializer
from .services import create_abuse_report


class ReportCreateView(APIView):
    permission_classes = [IsActiveNonSuspended]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(tags=["Moderation"], request=AbuseReportCreateSerializer, responses=AbuseReportSerializer, summary="Submit an abuse report")
    def post(self, request):
        serializer = AbuseReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = create_abuse_report(reporter=request.user, data=serializer.validated_data)
        return Response(AbuseReportSerializer(report).data, status=status.HTTP_201_CREATED)


class MyReportsListView(generics.ListAPIView):
    permission_classes = [IsActiveNonSuspended]
    serializer_class = AbuseReportSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AbuseReport.objects.none()
        return AbuseReport.objects.filter(reporter=self.request.user).select_related("trade_category")

    @extend_schema(tags=["Moderation"], summary="List abuse reports submitted by current user")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
