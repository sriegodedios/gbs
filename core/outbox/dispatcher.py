from django.db import transaction
from django.utils import timezone

from core.events import event_bus
from core.contracts.events.serialization import deserialize_event

from .models import OutboxEvent


def dispatch_event(record: OutboxEvent) -> None:
    # Deserialize the event
    event = deserialize_event(
        event_type=record.event_type,
        event_id=record.id,
        occurred_at=record.occurred_at,
        payload=record.payload,
    )
    # Validate subscribers
    if not event_bus.has_subscribers(type(event)):
        raise RuntimeError(
            f"No subscribers for {record.event_type}"
    )
    # Publish the event
    event_bus.publish(event)

    # Update and persist dispatch timestamp
    record.dispatched_at = timezone.now()
    record.save(update_fields=["dispatched_at"])


@transaction.atomic
def dispatch_next_event() -> bool:
    # Select and lock the next undispatched event
    event_record = (
        OutboxEvent.objects
        .select_for_update(skip_locked=True)
        .filter(dispatched_at__isnull=True)
        .order_by("created_at", "id")
        .first()
    )
  
    # Handle the absence of an event
    if event_record is None:
      return False
    
    # Invoke the shared dispatch operation
    dispatch_event(event_record)

    # Return the result
    return True
