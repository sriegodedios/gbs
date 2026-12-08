from collections import defaultdict
from typing import Callable, cast

from ..base import DomainEvent
from ..bus import EventBus, E


class InMemoryEventBus(EventBus):

    def __init__(self):
        self._handlers: dict[
            type[DomainEvent],
            list[Callable[[DomainEvent], None]],
        ] = defaultdict(list)

    def subscribe(
        self,
        event_type: type[E],
        handler: Callable[[E], None],
    ) -> None:

        handlers = self._handlers[event_type]

        if handler not in handlers:
            handlers.append(
                cast(Callable[[DomainEvent], None], handler)
            )

    def unsubscribe(
        self,
        event_type: type[E],
        handler: Callable[[E], None],
    ) -> None:

        handlers = self._handlers.get(event_type, [])

        if handler in handlers:
            handlers.remove(
                cast(Callable[[DomainEvent], None], handler)
            )

    def publish(self, event: DomainEvent) -> None:

        handlers = tuple(
            self._handlers.get(type(event), [])
        )

        for handler in handlers:
            handler(event)

    def has_subscribers(
        self,
        event_type: type[DomainEvent],
    ) -> bool:

        return bool(self._handlers.get(event_type))