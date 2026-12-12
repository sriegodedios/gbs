from core.events import DomainEvent
from core.contracts.events.serialization import serialize_event
from uuid import UUID
from django.utils import timezone

from .models import OutboxEvent


def record_event(
    event: DomainEvent,
    *,
    requires_acknowledgment: bool = True,
) -> OutboxEvent:

    event_type, payload = serialize_event(event)

    return OutboxEvent.objects.create(
        id=event.event_id,
        event_type=event_type,
        payload=payload,
        occurred_at=event.occurred_at,
        requires_acknowledgment=requires_acknowledgment,
    )


def acknowledge_event(event_id: UUID) -> bool:

    update_count = OutboxEvent.objects.filter(
        id=event_id,
        requires_acknowledgment=True,
        acknowledged_at__isnull=True,
    ).update(
        acknowledged_at=timezone.now(),
    )

    return update_count >= 1 