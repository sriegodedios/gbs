from .base import DomainEvent
from .bus import EventBus
from .backends.memory import InMemoryEventBus


event_bus: EventBus = InMemoryEventBus()


__all__ = [
    "DomainEvent",
    "EventBus",
    "event_bus",
]