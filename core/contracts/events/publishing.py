from dataclasses import dataclass
from uuid import UUID

from core.events import DomainEvent

# Implement PublicationAccepted here
@dataclass(frozen=True, kw_only=True)
class PublicationAccepted(DomainEvent):
   source_event_id: UUID
   publication_id: UUID
   post_id: UUID