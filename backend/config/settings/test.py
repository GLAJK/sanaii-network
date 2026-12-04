"""Test settings — uses PostgreSQL when POSTGRES_HOST is set in CI/Docker, otherwise SQLite for fast local runs."""
import os
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet

from .base import *  # noqa: F401,F403

DEBUG = False
SECRET_KEY = "test-secret-key-not-for-production-sanaii-network-2026"
ID_ENCRYPTION_KEY = os.environ.get("ID_ENCRYPTION_KEY") or Fernet.generate_key().decode()
ID_HASH_SECRET = "test-id-hmac-secret-not-for-production"

# Use SQLite locally if Postgres isn't explicitly enabled for tests
if os.environ.get("TEST_USE_POSTGRES", "False").lower() != "true":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }

if os.environ.get("TEST_USE_REDIS", "False").lower() != "true":
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

_TEST_MEDIA = Path(tempfile.mkdtemp(prefix="sanaii_test_media_"))
MEDIA_ROOT = _TEST_MEDIA / "media"
PRIVATE_STORAGE_ROOT = _TEST_MEDIA / "private"
STATIC_ROOT = _TEST_MEDIA / "static"
MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
PRIVATE_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
STATIC_ROOT.mkdir(parents=True, exist_ok=True)

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",  # fast hashing in tests only
]

# Relax throttles in general tests unless specifically tested
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {
        "anon": "1000/minute",
        "user": "1000/minute",
        "auth": "1000/minute",
        "verification": "1000/hour",
        "ai": "1000/minute",
    },
}
