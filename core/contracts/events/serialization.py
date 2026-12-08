from datetime import datetime
from uuid import UUID

from core.events import DomainEvent
from .posts import PostSubmitted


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

    raise ValueError(
        f"Unsupported event type: {event_type}"
    )