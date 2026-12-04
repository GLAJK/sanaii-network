"""Public category endpoints."""
from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions

from .models import Category, Subcategory
from .serializers import CategorySerializer


class CategoryListView(generics.ListAPIView):
    """List active trade categories with their active subcategories."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        active_subs = Subcategory.objects.filter(is_active=True).order_by("slug")
        return (
            Category.objects.filter(is_active=True)
            .prefetch_related(Prefetch("subcategories", queryset=active_subs))
            .order_by("sort_order", "slug")
        )

    @extend_schema(tags=["Categories"], summary="List active trade categories and subcategories")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
