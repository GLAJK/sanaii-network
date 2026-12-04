from rest_framework import serializers

from apps.common.validators import validate_egyptian_phone

from .models import (
    ApplicationDocument,
    CompanyVerification,
    CompanyVerificationDocument,
    CraftsmanApplication,
)


class ApplicationDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationDocument
        fields = ("id", "document_type", "file", "notes", "created_at")
        read_only_fields = ("id", "created_at")


class CraftsmanApplicationSerializer(serializers.ModelSerializer):
    craftsman_id = serializers.UUIDField(source="craftsman.id", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    subcategory_slug = serializers.CharField(source="subcategory.slug", read_only=True, default=None)
    documents = ApplicationDocumentSerializer(many=True, read_only=True)
    has_id_image = serializers.SerializerMethodField()

    class Meta:
        model = CraftsmanApplication
        fields = (
            "id",
            "craftsman_id",
            "full_name",
            "birth_date",
            "gender",
            "governorate",
            "phone",
            "category_slug",
            "subcategory_slug",
            "experience_years",
            "skills_snapshot",
            "status",
            "has_id_image",
            "id_image_expires_at",
            "id_image_purged_at",
            "ai_trust_score",
            "ai_recommendation",
            "ai_verification_result",
            "admin_notes",
            "decision_at",
            "documents",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_has_id_image(self, obj: CraftsmanApplication) -> bool:
        return bool(obj.encrypted_id_image_key) and obj.id_image_purged_at is None


class CraftsmanApplicationCreateSerializer(serializers.Serializer):
    national_id = serializers.CharField(write_only=True)
    full_name = serializers.CharField(max_length=150)
    birth_date = serializers.DateField()
    gender = serializers.ChoiceField(choices=["male", "female"])
    governorate = serializers.CharField(max_length=100)
    phone = serializers.CharField(max_length=20)
    category_slug = serializers.CharField(required=False, allow_null=True)
    subcategory_slug = serializers.CharField(required=False, allow_null=True)
    experience_years = serializers.IntegerField(min_value=0, max_value=70, required=False, default=0)
    proof_docs_count = serializers.IntegerField(min_value=0, max_value=20, required=False, default=0)
    id_name_on_card = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate_phone(self, value):
        return validate_egyptian_phone(value)


class CompanyVerificationDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyVerificationDocument
        fields = ("id", "document_type", "file", "notes", "created_at")
        read_only_fields = ("id", "created_at")


class CompanyVerificationSerializer(serializers.ModelSerializer):
    company_id = serializers.UUIDField(source="company.id", read_only=True)
    company_name = serializers.CharField(source="company.company_name", read_only=True)
    documents = CompanyVerificationDocumentSerializer(many=True, read_only=True)

    class Meta:
        model = CompanyVerification
        fields = (
            "id",
            "company_id",
            "company_name",
            "business_registration_number",
            "tax_card_number",
            "notes",
            "status",
            "admin_notes",
            "decision_at",
            "documents",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class CompanyVerificationCreateSerializer(serializers.Serializer):
    business_registration_number = serializers.CharField(max_length=80)
    tax_card_number = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
