from datetime import datetime
from uuid import UUID

from core.events import DomainEvent
from .posts import PostSubmitted
from .publishing import PublicationAccepted
from .scheduling import PublicationRequested


def serialize_event(event: DomainEvent) -> tuple[str, dict]:

    if isinstance(event, PostSubmitted):
        return "posts.submitted.v1", {
            "post_id": str(event.post_id),
            "release_on": (
                event.release_on.isoformat()
                if event.release_on
                else None
            ),
        }

    if isinstance(event, PublicationAccepted):
        return "publishing.accepted.v1", {
            "source_event_id": str(event.source_event_id),
            "publication_id": str(event.publication_id),
            "post_id": str(event.post_id),
        }

    if isinstance(event, PublicationRequested):
        return "scheduling.publication_requested.v1", {
            "schedule_id": str(event.schedule_id),
            "post_id": str(event.post_id),
        }

    raise ValueError(
        f"Unsupported event: {type(event).__name__}"
    )


def deserialize_event(
    event_type: str,
    event_id: UUID,
    occurred_at: datetime,
    payload: dict,
) -> DomainEvent:

    if event_type == "posts.submitted.v1":

        release_on = payload.get("release_on")

        return PostSubmitted(
            event_id=event_id,
            occurred_at=occurred_at,
            post_id=UUID(payload["post_id"]),
            release_on=(
                datetime.fromisoformat(release_on)
                if release_on
                else None
            ),
        )

    if event_type == "publishing.accepted.v1":
        return PublicationAccepted(
            event_id=event_id,
            occurred_at=occurred_at,
            source_event_id=UUID(payload["source_event_id"]),
            publication_id=UUID(payload["publication_id"]),
            post_id=UUID(payload["post_id"]),
        )

    if event_type == "scheduling.publication_requested.v1":
        return PublicationRequested(
            event_id=event_id,
            occurred_at=occurred_at,
            schedule_id=UUID(payload["schedule_id"]),
            post_id=UUID(payload["post_id"]),
        )

    raise ValueError(
        f"Unsupported event type: {event_type}"
    )
