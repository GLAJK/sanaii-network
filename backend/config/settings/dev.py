"""Development settings."""
from .base import *  # noqa: F401,F403
from .base import _env_list

DEBUG = True
ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,0.0.0.0,backend")
