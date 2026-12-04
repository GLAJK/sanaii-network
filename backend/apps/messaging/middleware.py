"""JWT authentication middleware for Django Channels WebSocket connections."""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User


@database_sync_to_async
def _get_user_from_token(raw_token: str):
    try:
        token = AccessToken(raw_token)
        user_id = token.get("user_id")
        if not user_id:
            return AnonymousUser()
        user = User.objects.select_related("sub_admin_scope").filter(id=user_id).first()
        if user is None or not user.is_active or user.is_suspended:
            return AnonymousUser()
        return user
    except (TokenError, Exception):
        return AnonymousUser()


class JWTAuthMiddleware:
    """Authenticate WebSocket scope using `?token=<jwt>` or `Authorization: Bearer <jwt>`."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        token = None
        headers = dict(scope.get("headers", []))
        auth_header = headers.get(b"authorization", b"").decode("utf-8", errors="ignore")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()

        if not token:
            qs = parse_qs(scope.get("query_string", b"").decode("utf-8", errors="ignore"))
            token_list = qs.get("token")
            if token_list:
                token = token_list[0].strip()

        scope["user"] = await _get_user_from_token(token) if token else AnonymousUser()
        return await self.inner(scope, receive, send)


def JWTAuthMiddlewareStack(inner):
    return JWTAuthMiddleware(inner)
