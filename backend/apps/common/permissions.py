"""Centralized Role-Based, Ownership, and Trade-Scoped Authorization Permissions."""
from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.accounts.models import UserRole


def get_sub_admin_category_id(user):
    """Return the Category UUID assigned to a Sub-Admin, or None."""
    if not user or not user.is_authenticated or user.role != UserRole.SUB_ADMIN:
        return None
    scope = getattr(user, "sub_admin_scope", None)
    return scope.category_id if scope else None


class IsActiveNonSuspended(BasePermission):
    """Ensure authenticated user is active and not suspended."""

    message = "Your account is inactive or suspended."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and not user.is_suspended)


class RolePermission(BasePermission):
    """Base permission requiring user to have one of `allowed_roles`."""

    allowed_roles: tuple[str, ...] = ()

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active and not user.is_suspended):
            return False
        return user.role in self.allowed_roles


class IsCustomer(RolePermission):
    allowed_roles = (UserRole.CUSTOMER,)


class IsCraftsman(RolePermission):
    allowed_roles = (UserRole.CRAFTSMAN,)


class IsCompany(RolePermission):
    allowed_roles = (UserRole.COMPANY,)


class IsCustomerOrCompany(RolePermission):
    allowed_roles = (UserRole.CUSTOMER, UserRole.COMPANY)


class IsMainAdmin(RolePermission):
    allowed_roles = (UserRole.MAIN_ADMIN,)


class IsAdminOrSubAdmin(RolePermission):
    allowed_roles = (UserRole.MAIN_ADMIN, UserRole.SUB_ADMIN)

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.user.role == UserRole.SUB_ADMIN:
            return get_sub_admin_category_id(request.user) is not None
        return True


class IsOwnerOrReadOnly(BasePermission):
    """Object-level ownership check for SAFE_METHODS vs mutations."""

    owner_field = "owner"

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        owner = getattr(obj, self.owner_field, None)
        return owner == request.user


class TradeScopedAdminPermission(IsAdminOrSubAdmin):
    """Enforces Main Admin full access and Sub-Admin strict single-trade scope."""

    def has_object_permission(self, request, view, obj):
        if request.user.role == UserRole.MAIN_ADMIN:
            return True
        if request.user.role != UserRole.SUB_ADMIN:
            return False
        sub_cat_id = get_sub_admin_category_id(request.user)
        if not sub_cat_id:
            return False
        obj_cat_id = getattr(obj, "category_id", None)
        if obj_cat_id is None and hasattr(obj, "trade_category_id"):
            obj_cat_id = obj.trade_category_id
        if obj_cat_id is None and hasattr(obj, "craftsman"):
            obj_cat_id = getattr(obj.craftsman, "category_id", None)
        return obj_cat_id == sub_cat_id
