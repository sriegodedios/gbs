from core.contracts.events import (
    PostSubmitted,
    PublicationAccepted,
)
from core.outbox.services import acknowledge_event
from scheduling.services.scheduling import schedule_post


def handle_post_submitted(event: PostSubmitted) -> None:

    schedule_post(
        post_id=event.post_id,
        release_on=event.release_on,
    )


def handle_publication_accepted(
    event: PublicationAccepted,
) -> None:
    # Acknowledge the original publication request
    acknowledge_event(
      event_id=event.source_event_id,
    )
