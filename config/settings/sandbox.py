from . import *

from django.core.exceptions import ImproperlyConfigured


# Enforce sandbox isolation.
if DATABASES["default"]["NAME"] != "gbs_sandbox":
    raise ImproperlyConfigured(
        "Sandbox database required."
    )

if CACHES["default"]["LOCATION"] != "redis://127.0.0.1:6379/2":
    raise ImproperlyConfigured(
        "Sandbox Redis cache required."
    )

if CELERY_BROKER_URL != "redis://127.0.0.1:6379/3":
    raise ImproperlyConfigured(
        "Sandbox Celery broker required."
    )


PUBLICATION_EXECUTION_ENABLED = True