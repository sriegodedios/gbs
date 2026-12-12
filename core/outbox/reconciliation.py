from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import OutboxEvent
from .dispatcher import dispatch_event


def get_overdue_events():
    cutoff = timezone.now() - timedelta(
        seconds=settings.OUTBOX_ACK_TIMEOUT_SECONDS
    )

    return OutboxEvent.objects.filter(
        dispatched_at__isnull=False,
        requires_acknowledgment=True,
        acknowledged_at__isnull=True,
        dispatched_at__lte=cutoff,
    )


@transaction.atomic
def reconcile_next_event() -> bool:
    overdue = (
        get_overdue_events()
        .select_for_update(skip_locked=True)
        .order_by("dispatched_at", "id")
        .first()
    )

    if overdue is None:
        return False

    dispatch_event(overdue)

    return True
