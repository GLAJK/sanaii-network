"""Centralized input, file upload, and geo validators."""
import math
import os
import re
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
EGYPT_PHONE_RE = re.compile(r"^01[0125]\d{8}$")


def to_ascii_digits(value: str) -> str:
    return str(value or "").translate(_AR_DIGITS)


def normalize_egyptian_phone(phone: str) -> str:
    """Normalize Egyptian mobile numbers (supports +20 / 0020 / Arabic digits)."""
    digits = re.sub(r"[\s\-()]", "", to_ascii_digits(phone))
    if digits.startswith("+20"):
        digits = "0" + digits[3:]
    elif digits.startswith("0020"):
        digits = "0" + digits[4:]
    elif digits.startswith("20") and len(digits) == 12:
        digits = "0" + digits[2:]
    return digits


def validate_egyptian_phone(phone: str) -> str:
    normalized = normalize_egyptian_phone(phone)
    if not EGYPT_PHONE_RE.match(normalized):
        raise ValidationError("Enter a valid Egyptian mobile number (010, 011, 012, or 015 + 8 digits).")
    return normalized


_ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
_ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/jpg", "image/png", "image/webp", "application/octet-stream"}
_ALLOWED_PDF_MIMES = {"application/pdf", "application/octet-stream"}


def sanitize_upload_filename(filename: str) -> str:
    """Strip directory traversal and unsafe characters from uploaded filenames."""
    base = os.path.basename(filename or "upload")
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return clean[:120] or "upload"


def validate_image_file(uploaded_file, max_bytes: int | None = None) -> None:
    """Validate uploaded image extension, MIME type, size, and actual Pillow format."""
    max_size = max_bytes or settings.MAX_IMAGE_UPLOAD_BYTES
    if uploaded_file.size > max_size:
        raise ValidationError(f"Image file size must not exceed {max_size // (1024 * 1024)} MB.")

    uploaded_file.name = sanitize_upload_filename(getattr(uploaded_file, "name", "image.jpg"))
    ext = os.path.splitext(uploaded_file.name)[1].lstrip(".").lower()
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(f"Unsupported image format. Allowed: {', '.join(settings.ALLOWED_IMAGE_EXTENSIONS)}.")

    content_type = (getattr(uploaded_file, "content_type", "") or "").split(";")[0].strip().lower()
    if content_type and content_type not in _ALLOWED_IMAGE_MIMES:
        raise ValidationError("Unsupported image MIME content type.")

    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    try:
        raw = uploaded_file.read()
        with Image.open(BytesIO(raw)) as img:
            fmt = (img.format or "").upper()
            img.verify()
        if fmt not in _ALLOWED_IMAGE_FORMATS:
            raise ValidationError(f"Unsupported image binary format '{fmt}'.")
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError("Uploaded file is not a valid image.") from exc
    finally:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(pos)


def validate_document_file(uploaded_file, max_bytes: int | None = None) -> None:
    """Validate supporting verification document (image or PDF) up to max size."""
    max_size = max_bytes or settings.MAX_DOCUMENT_UPLOAD_BYTES
    if uploaded_file.size > max_size:
        raise ValidationError(f"Document file size must not exceed {max_size // (1024 * 1024)} MB.")

    uploaded_file.name = sanitize_upload_filename(getattr(uploaded_file, "name", "document"))
    ext = os.path.splitext(uploaded_file.name)[1].lstrip(".").lower()
    if ext not in settings.ALLOWED_DOCUMENT_EXTENSIONS:
        raise ValidationError(
            f"Unsupported document format. Allowed: {', '.join(settings.ALLOWED_DOCUMENT_EXTENSIONS)}."
        )

    if ext == "pdf":
        content_type = (getattr(uploaded_file, "content_type", "") or "").split(";")[0].strip().lower()
        if content_type and content_type not in _ALLOWED_PDF_MIMES:
            raise ValidationError("Unsupported PDF MIME content type.")
        pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
        try:
            header = uploaded_file.read(5)
            if header != b"%PDF-":
                raise ValidationError("Uploaded PDF file is invalid or corrupted.")
        finally:
            if hasattr(uploaded_file, "seek"):
                uploaded_file.seek(pos)
    else:
        validate_image_file(uploaded_file, max_bytes=max_size)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two coordinates in kilometers."""
    r = 6371.0
    p1, l1, p2, l2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin((l2 - l1) / 2) ** 2
    return r * 2 * math.asin(math.sqrt(a))
