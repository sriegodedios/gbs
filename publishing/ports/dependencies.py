from collections.abc import Callable
from typing import Protocol
from uuid import UUID

from core.contracts.queries.posts import PublicationContent
from core.contracts.queries.media import MediaPayload

from publishing.ports.publisher import Publisher


PublicationRunner = Callable[[UUID], bool]

PublicationContentReader = Callable[
    [UUID],
    PublicationContent,
]

PublisherResolver = Callable[
    [str],
    Publisher,
]


class MediaReader(Protocol):

    def __call__(
        self,
        media_id: UUID,
        *,
        max_bytes: int,
    ) -> MediaPayload:
        ...