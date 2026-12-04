"""Craftsman portfolio, skill, certificate, and multi-photo management views."""
from django.db import IntegrityError, transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.categories.models import Category, Subcategory
from apps.common.permissions import IsCraftsman
from apps.common.validators import validate_image_file
from apps.profiles.services import get_or_init_profile, recalculate_craftsman_completeness

from .models import Certificate, CraftsmanSkill, PortfolioImage, PortfolioItem
from .serializers import (
    CertificateSerializer,
    CraftsmanSkillSerializer,
    PortfolioImageSerializer,
    PortfolioItemSerializer,
)


def _resolve_trade(cat_slug: str | None, sub_slug: str | None):
    category = None
    subcategory = None
    if sub_slug:
        subcategory = Subcategory.objects.filter(slug=sub_slug, is_active=True).select_related("category").first()
        if not subcategory:
            raise ValidationError({"subcategory_slug": f"Unknown subcategory '{sub_slug}'."})
        category = subcategory.category
    elif cat_slug:
        category = Category.objects.filter(slug=cat_slug, is_active=True).first()
        if not category:
            raise ValidationError({"category_slug": f"Unknown category '{cat_slug}'."})
    return category, subcategory


class MyPortfolioListCreateView(APIView):
    permission_classes = [IsCraftsman]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(tags=["Portfolios"], responses=PortfolioItemSerializer(many=True), summary="List my portfolio items")
    def get(self, request):
        profile = get_or_init_profile(request.user)
        items = profile.portfolio_items.prefetch_related("images", "skills").select_related("category", "subcategory")
        return Response(PortfolioItemSerializer(items, many=True).data)

    @extend_schema(tags=["Portfolios"], request=PortfolioItemSerializer, responses={201: PortfolioItemSerializer}, summary="Create a portfolio item")
    @transaction.atomic
    def post(self, request):
        profile = get_or_init_profile(request.user)
        serializer = PortfolioItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)

        cat, sub = _resolve_trade(data.pop("category_slug", None), data.pop("subcategory_slug", None))
        skills = data.pop("skills", [])
        for s in skills:
            if s.craftsman_id != profile.id:
                raise ValidationError({"skill_ids": "You may only link your own skills."})

        item = PortfolioItem.objects.create(
            craftsman=profile,
            category=cat or profile.category,
            subcategory=sub or profile.subcategory,
            **data,
        )
        if skills:
            item.skills.set(skills)

        # Optional inline multiple images uploaded with 'images'
        uploaded_images = request.FILES.getlist("images")
        for idx, img_file in enumerate(uploaded_images):
            validate_image_file(img_file)
            img_serializer = PortfolioImageSerializer(data={"image": img_file, "sort_order": idx})
            img_serializer.is_valid(raise_exception=True)
            PortfolioImage.objects.create(portfolio_item=item, **img_serializer.validated_data)

        recalculate_craftsman_completeness(profile)
        return Response(PortfolioItemSerializer(item).data, status=status.HTTP_201_CREATED)


class MyPortfolioDetailView(APIView):
    permission_classes = [IsCraftsman]

    def _get_item(self, request, id):
        profile = get_or_init_profile(request.user)
        return generics.get_object_or_404(PortfolioItem, id=id, craftsman=profile), profile

    @extend_schema(tags=["Portfolios"], responses=PortfolioItemSerializer, summary="Get my portfolio item")
    def get(self, request, id):
        item, _ = self._get_item(request, id)
        return Response(PortfolioItemSerializer(item).data)

    @extend_schema(tags=["Portfolios"], request=PortfolioItemSerializer, responses=PortfolioItemSerializer, summary="Update my portfolio item")
    @transaction.atomic
    def patch(self, request, id):
        item, profile = self._get_item(request, id)
        serializer = PortfolioItemSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)

        if "category_slug" in data or "subcategory_slug" in data:
            cat, sub = _resolve_trade(data.pop("category_slug", None), data.pop("subcategory_slug", None))
            item.category = cat
            item.subcategory = sub

        skills = data.pop("skills", None)
        if skills is not None:
            for s in skills:
                if s.craftsman_id != profile.id:
                    raise ValidationError({"skill_ids": "You may only link your own skills."})
            item.skills.set(skills)

        for k, v in data.items():
            setattr(item, k, v)
        item.save()
        recalculate_craftsman_completeness(profile)
        return Response(PortfolioItemSerializer(item).data)

    @extend_schema(tags=["Portfolios"], responses={204: None}, summary="Delete my portfolio item")
    def delete(self, request, id):
        item, profile = self._get_item(request, id)
        item.delete()
        recalculate_craftsman_completeness(profile)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyPortfolioImagesUploadView(APIView):
    permission_classes = [IsCraftsman]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=["Portfolios"], request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT}, summary="Upload one or more photos to a portfolio item")
    @transaction.atomic
    def post(self, request, id):
        profile = get_or_init_profile(request.user)
        item = generics.get_object_or_404(PortfolioItem, id=id, craftsman=profile)
        files = request.FILES.getlist("images") or ([request.FILES["image"]] if "image" in request.FILES else [])
        if not files:
            raise ValidationError({"images": "Provide at least one image file."})

        created = []
        base_order = item.images.count()
        for idx, img_file in enumerate(files):
            validate_image_file(img_file)
            ser = PortfolioImageSerializer(
                data={"image": img_file, "caption": request.data.get("caption", ""), "sort_order": base_order + idx}
            )
            ser.is_valid(raise_exception=True)
            img = PortfolioImage.objects.create(portfolio_item=item, **ser.validated_data)
            created.append(PortfolioImageSerializer(img).data)

        recalculate_craftsman_completeness(profile)
        return Response({"images": created}, status=status.HTTP_201_CREATED)


class MyPortfolioImageDeleteView(APIView):
    permission_classes = [IsCraftsman]

    @extend_schema(tags=["Portfolios"], responses={204: None}, summary="Delete a photo from my portfolio item")
    def delete(self, request, id, image_id):
        profile = get_or_init_profile(request.user)
        item = generics.get_object_or_404(PortfolioItem, id=id, craftsman=profile)
        img = generics.get_object_or_404(PortfolioImage, id=image_id, portfolio_item=item)
        img.delete()
        recalculate_craftsman_completeness(profile)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MySkillListCreateView(APIView):
    permission_classes = [IsCraftsman]

    @extend_schema(tags=["Portfolios"], responses=CraftsmanSkillSerializer(many=True), summary="List my skills")
    def get(self, request):
        profile = get_or_init_profile(request.user)
        return Response(CraftsmanSkillSerializer(profile.skills.all(), many=True).data)

    @extend_schema(tags=["Portfolios"], request=CraftsmanSkillSerializer, responses={201: CraftsmanSkillSerializer}, summary="Add a skill")
    def post(self, request):
        profile = get_or_init_profile(request.user)
        serializer = CraftsmanSkillSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        cat, sub = _resolve_trade(data.pop("category_slug", None), data.pop("subcategory_slug", None))
        try:
            skill = CraftsmanSkill.objects.create(
                craftsman=profile,
                name=data["name"].strip(),
                category=cat or profile.category,
                subcategory=sub or profile.subcategory,
            )
        except IntegrityError as exc:
            raise ValidationError({"name": "You already added this skill."}) from exc
        recalculate_craftsman_completeness(profile)
        return Response(CraftsmanSkillSerializer(skill).data, status=status.HTTP_201_CREATED)


class MySkillDeleteView(APIView):
    permission_classes = [IsCraftsman]

    @extend_schema(tags=["Portfolios"], responses={204: None}, summary="Remove a skill")
    def delete(self, request, id):
        profile = get_or_init_profile(request.user)
        skill = generics.get_object_or_404(CraftsmanSkill, id=id, craftsman=profile)
        skill.delete()
        recalculate_craftsman_completeness(profile)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyCertificateListCreateView(APIView):
    permission_classes = [IsCraftsman]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(tags=["Portfolios"], responses=CertificateSerializer(many=True), summary="List my certificates")
    def get(self, request):
        profile = get_or_init_profile(request.user)
        return Response(CertificateSerializer(profile.certificates.all(), many=True).data)

    @extend_schema(tags=["Portfolios"], request=CertificateSerializer, responses={201: CertificateSerializer}, summary="Add a certificate")
    def post(self, request):
        profile = get_or_init_profile(request.user)
        serializer = CertificateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cert = Certificate.objects.create(craftsman=profile, **serializer.validated_data)
        recalculate_craftsman_completeness(profile)
        return Response(CertificateSerializer(cert).data, status=status.HTTP_201_CREATED)


class MyCertificateDeleteView(APIView):
    permission_classes = [IsCraftsman]

    @extend_schema(tags=["Portfolios"], responses={204: None}, summary="Delete a certificate")
    def delete(self, request, id):
        profile = get_or_init_profile(request.user)
        cert = generics.get_object_or_404(Certificate, id=id, craftsman=profile)
        cert.delete()
        recalculate_craftsman_completeness(profile)
        return Response(status=status.HTTP_204_NO_CONTENT)
