from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from core.events import DomainEvent


@dataclass(frozen=True, kw_only=True)
class PostSubmitted(DomainEvent):
    post_id: UUID
    release_on: datetime | None = None