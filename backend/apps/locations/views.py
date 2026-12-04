from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions

from .models import SupportedCity
from .serializers import SupportedCitySerializer


class SupportedCityListView(generics.ListAPIView):
    """List AI-supported Egyptian cities and their reference coordinates."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = SupportedCitySerializer
    pagination_class = None
    queryset = SupportedCity.objects.filter(is_active=True).order_by("name_ar")

    @extend_schema(tags=["Locations"], summary="List supported Egyptian cities")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
