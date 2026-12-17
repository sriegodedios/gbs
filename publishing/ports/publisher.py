from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from collections.abc import Callable
from core.contracts.queries.media import MediaPayload

SendAuthorizer = Callable[[], None]


@dataclass(frozen=True, kw_only=True)
class PublishRequest:
    connection_id: UUID
    text: str
    media: tuple[MediaPayload, ...] = ()


@dataclass(frozen=True, kw_only=True)
class PublishResult:
    external_post_id: str


class Publisher(Protocol):
    def publish(
        self,
        request: PublishRequest,
        *,
        authorize_send: SendAuthorizer,
    ) -> PublishResult:
        ...