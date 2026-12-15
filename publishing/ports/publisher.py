from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from collections.abc import Callable

SendAuthorizer = Callable[[], None]


@dataclass(frozen=True, kw_only=True)
class PublishRequest:
    connection_id: UUID
    text: str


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