"""Celery, periodic tasks, and Outbox configuration."""

import os

CELERY_BROKER_URL = os.getenv(
    "CELERY_BROKER_URL",
    "redis://localhost:6379/1",
)

CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]

CELERY_TASK_IGNORE_RESULT = True

CELERY_TIMEZONE = "UTC"

CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True


CELERY_BEAT_SCHEDULE = {
    "dispatch-outbox-events": {
        "task": "outbox.dispatch_events",
        "schedule": 5.0,
        "options": {
            "expires": 5,
        },
    },
    "reconcile-outbox-events": {
        "task": "outbox.reconcile_events",
        "schedule": 30.0,
        "options": {
            "expires": 30.0,
        },
    },
    "dispatch-due-schedules": {
        "task": "scheduling.dispatch_schedules",
        "schedule": 5.0,
        "options": {
            "expires": 5,
        },
    },
}

# Outbox acknowledgment timeout in seconds
OUTBOX_ACK_TIMEOUT_SECONDS = 300

