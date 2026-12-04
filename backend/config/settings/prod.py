"""Production settings with strict security defaults."""
import os

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

if SECRET_KEY.startswith(("dev-only-", "change-me")):  # noqa: F405
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set to a strong secret in production.")
if not ID_ENCRYPTION_KEY or ID_ENCRYPTION_KEY.startswith("change-me"):  # noqa: F405
    raise ImproperlyConfigured("ID_ENCRYPTION_KEY must be configured with a valid Fernet key in production.")
try:
    Fernet(ID_ENCRYPTION_KEY.encode("utf-8") if isinstance(ID_ENCRYPTION_KEY, str) else ID_ENCRYPTION_KEY)  # noqa: F405
except Exception as exc:
    raise ImproperlyConfigured("ID_ENCRYPTION_KEY is not a valid Fernet key.") from exc

if ID_HASH_SECRET.startswith(("dev-", "change-me")):  # noqa: F405
    raise ImproperlyConfigured("ID_HASH_SECRET must be set to a strong secret in production.")

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "True").lower() == "true"
CSRF_COOKIE_SECURE = os.environ.get("CSRF_COOKIE_SECURE", "True").lower() == "true"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
