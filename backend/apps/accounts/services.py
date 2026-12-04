"""Account lifecycle services (registration, profile initialization, token issuance, suspension)."""
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common.exceptions import DomainError
from apps.common.validators import normalize_egyptian_phone
from apps.companies.models import CompanyProfile
from apps.profiles.models import CraftsmanProfile, CustomerProfile

from .models import PUBLIC_REGISTRATION_ROLES, User, UserRole


def issue_tokens_for_user(user: User) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


@transaction.atomic
def register_public_user(
    *,
    email: str,
    password: str,
    role: str,
    full_name: str = "",
    company_name: str = "",
    phone: str | None = None,
) -> tuple[User, dict[str, str]]:
    """Register a customer, craftsman, or company and initialize its role profile."""
    if role not in PUBLIC_REGISTRATION_ROLES:
        raise PermissionDenied("Administrative accounts cannot be created through public registration.")

    email_norm = email.strip().lower()
    if User.objects.filter(email__iexact=email_norm).exists():
        raise ValidationError({"email": "An account with this email already exists."})

    phone_norm = normalize_egyptian_phone(phone) if phone else None
    if phone_norm and User.objects.filter(phone=phone_norm).exists():
        raise ValidationError({"phone": "An account with this phone number already exists."})

    validate_password(password)

    user = User.objects.create_user(
        email=email_norm,
        password=password,
        role=role,
        phone=phone_norm,
    )

    if role == UserRole.CUSTOMER:
        CustomerProfile.objects.create(
            user=user,
            full_name=full_name.strip(),
            phone=phone_norm or "",
        )
    elif role == UserRole.CRAFTSMAN:
        CraftsmanProfile.objects.create(
            user=user,
            full_name=full_name.strip(),
        )
    elif role == UserRole.COMPANY:
        CompanyProfile.objects.create(
            user=user,
            company_name=(company_name or full_name).strip(),
            contact_email=email_norm,
            contact_phone=phone_norm or "",
        )

    tokens = issue_tokens_for_user(user)
    return user, tokens


def authenticate_user(*, email: str, password: str) -> tuple[User, dict[str, str]]:
    email_norm = (email or "").strip().lower()
    user = User.objects.filter(email__iexact=email_norm).first()
    if user is None:
        raise DomainError("Invalid email or password.", code="authentication_failed", status_code=401)

    if not user.is_active or user.is_suspended:
        raise DomainError("This account is inactive or suspended.", code="account_suspended", status_code=401)

    authed = authenticate(username=email_norm, password=password)
    if authed is None:
        raise DomainError("Invalid email or password.", code="authentication_failed", status_code=401)

    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    return user, issue_tokens_for_user(user)


def logout_refresh_token(raw_refresh: str) -> None:
    try:
        token = RefreshToken(raw_refresh)
        token.blacklist()
    except TokenError as exc:
        raise ValidationError({"refresh": "Invalid or expired refresh token."}) from exc


def change_user_password(*, user: User, old_password: str, new_password: str) -> None:
    if not user.check_password(old_password):
        raise ValidationError({"old_password": "Current password is incorrect."})
    validate_password(new_password, user=user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
