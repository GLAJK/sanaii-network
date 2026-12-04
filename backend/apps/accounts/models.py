"""User, administrative profile, and Sub-Admin trade scope models."""
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models

from apps.common.models import TimeStampedUUIDModel
from apps.common.validators import validate_egyptian_phone

from .managers import UserManager


class UserRole(models.TextChoices):
    CUSTOMER = "customer", "Customer"
    CRAFTSMAN = "craftsman", "Craftsman"
    COMPANY = "company", "Company"
    MAIN_ADMIN = "main_admin", "Main Admin"
    SUB_ADMIN = "sub_admin", "Sub-Admin"


PUBLIC_REGISTRATION_ROLES = (
    UserRole.CUSTOMER,
    UserRole.CRAFTSMAN,
    UserRole.COMPANY,
)


class User(AbstractBaseUser, PermissionsMixin, TimeStampedUUIDModel):
    """Platform account supporting five RBAC roles."""

    email = models.EmailField(unique=True, db_index=True)
    phone = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        validators=[validate_egyptian_phone],
    )
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.CUSTOMER,
        db_index=True,
    )
    is_active = models.BooleanField(default=True, db_index=True)
    is_staff = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False, db_index=True)
    suspension_reason = models.TextField(blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    date_joined = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "accounts_user"
        indexes = [
            models.Index(fields=["role", "is_active", "is_suspended"]),
        ]

    def __str__(self) -> str:
        return f"{self.email} ({self.role})"

    @property
    def is_admin_role(self) -> bool:
        return self.role in (UserRole.MAIN_ADMIN, UserRole.SUB_ADMIN)


class AdminProfile(TimeStampedUUIDModel):
    """Profile metadata for Main Admin and Sub-Admin accounts."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="admin_profile")
    full_name = models.CharField(max_length=150)
    department = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        db_table = "accounts_admin_profile"

    def __str__(self) -> str:
        return f"AdminProfile<{self.full_name}>"


class SubAdminScope(TimeStampedUUIDModel):
    """Binds each Sub-Admin account to exactly one trade category."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="sub_admin_scope")
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        related_name="sub_admins",
    )
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_sub_admins",
    )

    class Meta:
        db_table = "accounts_sub_admin_scope"

    def clean(self):
        if self.user and self.user.role != UserRole.SUB_ADMIN:
            raise ValidationError("SubAdminScope can only be assigned to users with role='sub_admin'.")

    def __str__(self) -> str:
        return f"SubAdmin<{self.user.email} -> {self.category.slug}>"
