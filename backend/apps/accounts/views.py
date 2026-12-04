"""Authentication and current-user API views."""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from apps.common.permissions import IsActiveNonSuspended
from apps.common.throttling import AuthRateThrottle

from .serializers import (
    ActiveUserTokenRefreshSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    RegisterSerializer,
    UserSerializer,
)
from .services import (
    authenticate_user,
    change_user_password,
    logout_refresh_token,
    register_public_user,
)


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    @extend_schema(tags=["Auth"], request=RegisterSerializer, responses={201: OpenApiTypes.OBJECT}, summary="Public account registration")
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = register_public_user(**serializer.validated_data)
        return Response(
            {"user": UserSerializer(user).data, "tokens": tokens},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    @extend_schema(tags=["Auth"], request=LoginSerializer, responses={200: OpenApiTypes.OBJECT}, summary="Login and obtain JWT pair")
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = authenticate_user(**serializer.validated_data)
        return Response({"user": UserSerializer(user).data, "tokens": tokens})


class RefreshTokenView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]
    serializer_class = ActiveUserTokenRefreshSerializer

    @extend_schema(tags=["Auth"], summary="Refresh and rotate access/refresh JWT tokens")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Auth"], request=LogoutSerializer, responses={200: OpenApiTypes.OBJECT}, summary="Blacklist refresh token")
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        logout_refresh_token(serializer.validated_data["refresh"])
        return Response({"detail": "Successfully logged out."})


class MeView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Auth"], responses=UserSerializer, summary="Current authenticated user")
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    permission_classes = [IsActiveNonSuspended]

    @extend_schema(tags=["Auth"], request=ChangePasswordSerializer, responses={200: OpenApiTypes.OBJECT}, summary="Change current user password")
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        change_user_password(
            user=request.user,
            old_password=serializer.validated_data["old_password"],
            new_password=serializer.validated_data["new_password"],
        )
        return Response({"detail": "Password changed successfully."})
