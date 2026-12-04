from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions

from .models import CompanyProfile
from .serializers import CompanyPublicSerializer


class CompanyPublicDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = CompanyPublicSerializer
    lookup_field = "id"

    def get_queryset(self):
        return CompanyProfile.objects.filter(
            user__is_active=True,
            user__is_suspended=False,
        ).select_related("business_location")

    @extend_schema(tags=["Companies"], summary="Get public company profile")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
