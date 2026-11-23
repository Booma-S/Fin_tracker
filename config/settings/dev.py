from .base import *  # noqa: F401, F403
from .base import STORAGES

DEBUG = True

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Use plain static storage in dev (no manifest hashing = faster reloads)
STORAGES["staticfiles"] = {
    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
}

# django-debug-toolbar (only active in dev)
INSTALLED_APPS = INSTALLED_APPS + ["debug_toolbar"]  # type: ignore[name-defined]
MIDDLEWARE = ["debug_toolbar.middleware.DebugToolbarMiddleware"] + MIDDLEWARE  # type: ignore[name-defined]
INTERNAL_IPS = ["127.0.0.1"]
