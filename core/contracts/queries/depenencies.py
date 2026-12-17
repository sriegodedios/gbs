from typing import Protocol
from uuid import UUID

from core.contracts.queries.media import MediaPayload


class MediaReader(Protocol):

    def __call__(
        self,
        media_id: UUID,
        *,
        max_bytes: int,
    ) -> MediaPayload:
        ...

    