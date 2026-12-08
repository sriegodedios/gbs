from abc import ABC, abstractmethod
from typing import Callable, TypeVar

from .base import DomainEvent


E = TypeVar("E", bound=DomainEvent)


class EventBus(ABC):
    """
    An abstract base class for an event bus that allows subscribing to, 
    unsubscribing from, and publishing domain events.
    """

    """
    Subscribe a handler to a specific type of domain event."""
    @abstractmethod
    def subscribe(
        self,
        event_type: type[E],
        handler: Callable[[E], None],
    ) -> None:
        pass

    """
    Unsubscribe a handler from a specific type of domain event."""
    @abstractmethod
    def unsubscribe(
        self,
        event_type: type[E],
        handler: Callable[[E], None],
    ) -> None:
        pass

    """
    Publish a domain event to all subscribed handlers."""
    @abstractmethod
    def publish(self, event: DomainEvent) -> None:
        pass

    @abstractmethod
    def has_subscribers(
        self,
        event_type: type[DomainEvent],
    ) -> bool:
        pass