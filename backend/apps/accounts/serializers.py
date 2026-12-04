"""Serializers for authentication and user identity endpoints."""
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import AuthenticationFailed

from apps.common.validators import validate_egyptian_phone

from .models import User, UserRole


class UserSerializer(serializers.ModelSerializer):
    trade_category = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "phone",
            "role",
            "is_active",
            "is_suspended",
            "date_joined",
            "trade_category",
        )
        read_only_fields = fields

    def get_trade_category(self, obj: User) -> str | None:
        if obj.role == UserRole.SUB_ADMIN and hasattr(obj, "sub_admin_scope"):
            return obj.sub_admin_scope.category.slug
        return None


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    role = serializers.ChoiceField(choices=[r.value for r in (UserRole.CUSTOMER, UserRole.CRAFTSMAN, UserRole.COMPANY)])
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    company_name = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, allow_null=True)

    def validate_phone(self, value):
        if not value:
            return None
        return validate_egyptian_phone(value)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})


class ActiveUserTokenRefreshSerializer(TokenRefreshSerializer):
    """Ensure suspended or inactive accounts cannot refresh tokens."""

    def validate(self, attrs):
        from rest_framework_simplejwt.exceptions import TokenError
        from rest_framework_simplejwt.tokens import RefreshToken

        try:
            token = RefreshToken(attrs["refresh"])
        except TokenError as exc:
            raise AuthenticationFailed("Invalid or expired refresh token.") from exc

        user = User.objects.filter(id=token["user_id"]).first()
        if user is None or not user.is_active or user.is_suspended:
            raise AuthenticationFailed("User account is inactive or suspended.")
        return super().validate(attrs)
