from django.db import transaction
from django.utils import timezone

from core.events import event_bus
from core.contracts.events.serialization import deserialize_event

from .models import OutboxEvent


@transaction.atomic
def dispatch_next_event() -> bool:

    record = (
        OutboxEvent.objects
        .select_for_update(skip_locked=True)
        .filter(dispatched_at__isnull=True)
        .order_by("created_at", "id")
        .first()
    )

    if record is None:
        return False

    event = deserialize_event(
        event_type=record.event_type,
        event_id=record.id,
        occurred_at=record.occurred_at,
        payload=record.payload,
    )

    if not event_bus.has_subscribers(type(event)):
        raise RuntimeError(
            f"No subscribers for {record.event_type}"
        )

    event_bus.publish(event)

    record.dispatched_at = timezone.now()

    record.save(update_fields=["dispatched_at"])

    return True