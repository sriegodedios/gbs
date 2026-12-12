from dataclasses import dataclass
from uuid import UUID

from core.events import DomainEvent


@dataclass(frozen=True, kw_only=True)
class PublicationRequested(DomainEvent):
    schedule_id: UUID
    post_id: UUID