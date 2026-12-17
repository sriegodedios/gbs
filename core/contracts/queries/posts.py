from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, kw_only=True)
class PublicationContent:
    post_id: UUID
    connection_id: UUID
    platform: str
    text: str
    media_ids: tuple[UUID, ...] = ()


class PublicationContentUnavailableError(Exception):
    pass
