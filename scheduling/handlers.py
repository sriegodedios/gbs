from core.contracts.events import PostSubmitted
from scheduling.services.scheduling import schedule_post


def handle_post_submitted(event: PostSubmitted) -> None:

    schedule_post(
        post_id=event.post_id,
        release_on=event.release_on,
    )