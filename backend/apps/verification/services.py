"""Verification workflows: local ID validation, encrypted ID storage, AI verification, and retention cleanup."""
import re
from datetime import date, timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import SubAdminScope, User, UserRole
from apps.ai_integration.client import AIServiceClientError
from apps.ai_integration.services import verify_national_id
from apps.categories.models import Category, Subcategory
from apps.common.exceptions import ConflictError, ExternalServiceError
from apps.common.storage import compute_id_hmac, private_encrypted_storage
from apps.common.validators import normalize_egyptian_phone, to_ascii_digits, validate_document_file, validate_image_file
from apps.companies.models import CompanyProfile
from apps.notifications.models import NotificationEventType
from apps.notifications.services import create_notification
from apps.profiles.models import CraftsmanProfile

from .models import (
    ApplicationDocument,
    ApplicationStatus,
    CompanyVerification,
    CompanyVerificationDocument,
    CraftsmanApplication,
)

ACTIVE_APPLICATION_STATUSES = (
    ApplicationStatus.SUBMITTED,
    ApplicationStatus.UNDER_REVIEW,
    ApplicationStatus.NEEDS_MORE_DOCUMENTS,
    ApplicationStatus.APPROVED,
)

_EG_GOV_CODES = {
    "01", "02", "03", "04", "11", "12", "13", "14", "15", "16", "17", "18", "19",
    "21", "22", "23", "24", "25", "26", "27", "28", "29", "31", "32", "33", "34", "35", "88",
}


def validate_egyptian_national_id_strict(raw_nid: str, today: date | None = None) -> dict:
    """Server-side validation of 14-digit Egyptian national ID including strict age >= 18."""
    today = today or date.today()
    nid = re.sub(r"\D", "", to_ascii_digits(raw_nid))
    if len(nid) != 14:
        raise ValidationError({"national_id": "National ID must be exactly 14 digits."})
    century = nid[0]
    if century not in ("2", "3"):
        raise ValidationError({"national_id": "National ID century digit is invalid."})
    yy, mm, dd, gov = int(nid[1:3]), int(nid[3:5]), int(nid[5:7]), nid[7:9]
    year = (1900 if century == "2" else 2000) + yy
    try:
        dob = date(year, mm, dd)
    except ValueError as exc:
        raise ValidationError({"national_id": "National ID contains an invalid birth date."}) from exc
    if dob > today:
        raise ValidationError({"national_id": "National ID birth date cannot be in the future."})
    if gov not in _EG_GOV_CODES:
        raise ValidationError({"national_id": "National ID governorate code is unknown."})
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    if age < 18:
        raise ValidationError({"national_id": "Applicant must be at least 18 years old."})
    return {
        "normalized": nid,
        "birth_date": dob,
        "gender": "male" if int(nid[12]) % 2 == 1 else "female",
        "age": age,
    }


def _sanitize_ai_verification_payload(res: dict) -> dict:
    """Defense-in-depth scrubbing to ensure zero raw IDs or OCR candidate digits are stored."""
    cleaned = dict(res or {})
    if isinstance(cleaned.get("parsed_id"), dict):
        parsed = dict(cleaned["parsed_id"])
        parsed.pop("national_id", None)
        parsed.pop("serial", None)
        cleaned["parsed_id"] = parsed
    if isinstance(cleaned.get("ocr"), dict):
        ocr = dict(cleaned["ocr"])
        ocr.pop("national_id", None)
        ocr.pop("candidates", None)
        cleaned["ocr"] = ocr
    return cleaned


def submit_craftsman_application(
    *,
    craftsman: CraftsmanProfile,
    data: dict,
    id_image_file=None,
) -> CraftsmanApplication:
    """Validate, encrypt ID image, persist application, then run AI /verify-id (never auto-approves)."""
    parsed_local = validate_egyptian_national_id_strict(data["national_id"])
    nid_hmac = compute_id_hmac(parsed_local["normalized"])
    phone_norm = normalize_egyptian_phone(data["phone"])

    sub_slug = data.get("subcategory_slug")
    cat_slug = data.get("category_slug")
    category: Category | None = None
    subcategory: Subcategory | None = None
    if sub_slug:
        subcategory = Subcategory.objects.filter(slug=sub_slug, is_active=True).select_related("category").first()
        if not subcategory:
            raise ValidationError({"subcategory_slug": f"Unknown subcategory '{sub_slug}'."})
        category = subcategory.category
    elif cat_slug:
        category = Category.objects.filter(slug=cat_slug, is_active=True).first()
        if not category:
            raise ValidationError({"category_slug": f"Unknown category '{cat_slug}'."})
    elif craftsman.category:
        category = craftsman.category
        subcategory = craftsman.subcategory
    else:
        raise ValidationError({"category_slug": "Trade category is required."})

    image_bytes: bytes | None = None
    encrypted_key = ""
    expires_at = None
    if id_image_file is not None:
        validate_image_file(id_image_file, max_bytes=settings.MAX_DOCUMENT_UPLOAD_BYTES)
        image_bytes = id_image_file.read()
        ext = (id_image_file.name.rsplit(".", 1)[-1].lower() if "." in (id_image_file.name or "") else "jpg")
        encrypted_key = private_encrypted_storage.save_encrypted(image_bytes, prefix="national_ids", ext=ext)
        expires_at = timezone.now() + timedelta(days=settings.ID_IMAGE_RETENTION_DAYS)

    sub_admin_scope = SubAdminScope.objects.filter(category=category).select_related("user").first()
    assigned_sub_admin = sub_admin_scope.user if sub_admin_scope else None

    # Step 1: Persist application inside atomic DB transaction BEFORE committing to AI duplicate registry
    try:
        with transaction.atomic():
            if CraftsmanApplication.objects.select_for_update().filter(
                national_id_hmac=nid_hmac,
                status__in=ACTIVE_APPLICATION_STATUSES,
            ).exists():
                raise ConflictError(
                    "An active or approved application with this national ID already exists.",
                    code="duplicate_application",
                )
            if CraftsmanApplication.objects.filter(
                craftsman=craftsman,
                status__in=[ApplicationStatus.SUBMITTED, ApplicationStatus.UNDER_REVIEW],
            ).exists():
                raise ConflictError(
                    "You already have a verification application under review.",
                    code="application_in_progress",
                )

            app = CraftsmanApplication.objects.create(
                craftsman=craftsman,
                full_name=data["full_name"].strip(),
                birth_date=data["birth_date"],
                gender=data["gender"],
                governorate=data["governorate"].strip(),
                phone=phone_norm,
                category=category,
                subcategory=subcategory,
                experience_years=data.get("experience_years", craftsman.experience_years),
                skills_snapshot=list(craftsman.skills.values_list("name", flat=True)),
                national_id_hmac=nid_hmac,
                encrypted_id_image_key=encrypted_key,
                id_image_expires_at=expires_at,
                status=ApplicationStatus.SUBMITTED,
                assigned_sub_admin=assigned_sub_admin,
            )
    except IntegrityError as exc:
        if encrypted_key:
            private_encrypted_storage.delete(encrypted_key)
        raise ConflictError(
            "An active or approved application with this national ID already exists.",
            code="duplicate_application",
        ) from exc
    except Exception:
        if encrypted_key:
            private_encrypted_storage.delete(encrypted_key)
        raise

    # Step 2: Run AI verification support AFTER application is persisted in PostgreSQL
    ai_form = {
        "national_id": parsed_local["normalized"],
        "full_name": app.full_name,
        "birth_date": app.birth_date.isoformat(),
        "gender": app.gender,
        "governorate": app.governorate,
        "phone": app.phone,
        "experience_years": app.experience_years,
        "proof_docs_count": int(data.get("proof_docs_count", 0)),
    }
    if data.get("id_name_on_card"):
        ai_form["id_name_on_card"] = data["id_name_on_card"]

    try:
        raw_ai = verify_national_id(
            form_data=ai_form,
            id_image_bytes=image_bytes,
            image_filename=(id_image_file.name if id_image_file and id_image_file.name else "id.jpg"),
            application_id=str(app.id),
            commit=True,
        )
        sanitized = _sanitize_ai_verification_payload(raw_ai)
        trust = sanitized.get("trust") or {}
        app.ai_verification_result = sanitized
        app.ai_trust_score = trust.get("trust_score")
        app.ai_recommendation = trust.get("recommendation", "manual_review")
    except (ExternalServiceError, AIServiceClientError) as exc:
        app.ai_verification_result = {"degraded": True, "error_code": exc.code}
        app.ai_recommendation = "manual_review"

    app.save(update_fields=["ai_verification_result", "ai_trust_score", "ai_recommendation", "updated_at"])

    if assigned_sub_admin:
        create_notification(
            recipient=assigned_sub_admin,
            event_type=NotificationEventType.APPLICATION_STATUS,
            title="New craftsman verification application",
            body=f"A new {category.name_ar} verification application was submitted.",
            payload={"application_id": str(app.id), "category": category.slug},
        )
    return app


def attach_application_document(
    *,
    application: CraftsmanApplication,
    actor: User,
    document_type: str,
    file,
    notes: str = "",
) -> ApplicationDocument:
    if application.craftsman.user_id != actor.id:
        raise PermissionDenied("Only the applicant can upload documents to this application.")
    if application.status in (ApplicationStatus.APPROVED, ApplicationStatus.REJECTED):
        raise ValidationError({"status": "Cannot upload documents to a finalized application."})
    doc = ApplicationDocument.objects.create(
        application=application,
        document_type=document_type,
        file=file,
        notes=notes,
    )
    if application.status == ApplicationStatus.NEEDS_MORE_DOCUMENTS:
        application.status = ApplicationStatus.SUBMITTED
        application.save(update_fields=["status", "updated_at"])
    return doc


def decrypt_application_id_image(*, application: CraftsmanApplication, actor: User) -> bytes:
    """Strictly restrict decrypted national ID image access to Main Admin or trade's Sub-Admin."""
    if actor.role == UserRole.MAIN_ADMIN:
        pass
    elif actor.role == UserRole.SUB_ADMIN:
        scope = getattr(actor, "sub_admin_scope", None)
        if not scope or scope.category_id != application.category_id:
            raise PermissionDenied("You may only view ID documents for your assigned trade.")
    else:
        raise PermissionDenied("Only authorized administrators can access national ID documents.")

    if not application.encrypted_id_image_key or application.id_image_purged_at is not None:
        raise ValidationError({"id_image": "No active ID image is stored for this application."})
    return private_encrypted_storage.read_decrypted(application.encrypted_id_image_key)


def cleanup_expired_id_documents() -> int:
    """Delete expired encrypted national ID images past their retention period."""
    now = timezone.now()
    expired = CraftsmanApplication.objects.filter(
        encrypted_id_image_key__gt="",
        id_image_purged_at__isnull=True,
        id_image_expires_at__lte=now,
    )
    count = 0
    for app in expired:
        private_encrypted_storage.delete(app.encrypted_id_image_key)
        app.encrypted_id_image_key = ""
        app.id_image_purged_at = now
        app.save(update_fields=["encrypted_id_image_key", "id_image_purged_at", "updated_at"])
        count += 1
    return count


@transaction.atomic
def submit_company_verification(
    *,
    company: CompanyProfile,
    business_registration_number: str,
    tax_card_number: str = "",
    notes: str = "",
    documents: list[tuple[str, object]] | None = None,
) -> CompanyVerification:
    if CompanyVerification.objects.filter(
        company=company,
        status__in=[ApplicationStatus.SUBMITTED, ApplicationStatus.UNDER_REVIEW],
    ).exists():
        raise ConflictError("A company verification request is already under review.")

    docs = documents or []
    for _, file_obj in docs:
        validate_document_file(file_obj)
    provided_types = {doc_type for doc_type, _ in docs}
    required_types = set(getattr(settings, "COMPANY_VERIFICATION_REQUIRED_DOCS", []))
    missing = sorted(required_types - provided_types)
    if missing:
        raise ValidationError(
            {"documents": f"Missing required company verification documents: {', '.join(missing)}."}
        )

    verification = CompanyVerification.objects.create(
        company=company,
        business_registration_number=business_registration_number.strip(),
        tax_card_number=(tax_card_number or "").strip(),
        notes=(notes or "").strip(),
        status=ApplicationStatus.SUBMITTED,
    )
    for doc_type, file_obj in docs:
        CompanyVerificationDocument.objects.create(
            verification=verification,
            document_type=doc_type,
            file=file_obj,
        )

    company.commercial_registration_number = verification.business_registration_number
    if verification.tax_card_number:
        company.tax_number = verification.tax_card_number
    company.save(update_fields=["commercial_registration_number", "tax_number", "updated_at"])

    return verification
