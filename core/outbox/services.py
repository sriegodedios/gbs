from core.events import DomainEvent
from core.contracts.events.serialization import serialize_event

from .models import OutboxEvent


def record_event(event: DomainEvent) -> OutboxEvent:

    event_type, payload = serialize_event(event)

    return OutboxEvent.objects.create(
        id=event.event_id,
        event_type=event_type,
        payload=payload,
        occurred_at=event.occurred_at,
    )