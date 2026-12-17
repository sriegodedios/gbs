from django.db.models import Prefetch
from django.utils import timezone

from posts.models.posts.posts import PostStatus, PostType
from scheduling.models import Schedule, ScheduleStatus
from publishing.models import (
    Publication,
    PublicationAttempt,
    PublicationStatus,
)


def get_post_delivery_states(posts) -> dict:
    """
    Build delivery projections for a collection of posts.

    This service does not modify domain state or invoke
    external platform APIs.
    """

    posts = list(posts)

    if not posts:
        return {}

    post_ids = [post.id for post in posts]

    schedules = {
        schedule.post_id: schedule
        for schedule in Schedule.objects.filter(
            post_id__in=post_ids,
        )
    }

    publications = {
        publication.post_id: publication
        for publication in Publication.objects.filter(
            post_id__in=post_ids,
        ).prefetch_related(
            Prefetch(
                "attempts",
                queryset=PublicationAttempt.objects.order_by(
                    "-created_at",
                    "-id",
                ),
                to_attr="delivery_attempts",
            )
        )
    }

    now = timezone.now()

    return {
        post.id: build_delivery_state(
            post=post,
            schedule=schedules.get(post.id),
            publication=publications.get(post.id),
            now=now,
        )
        for post in posts
    }


def build_delivery_state(
    *,
    post,
    schedule,
    publication,
    now,
) -> dict:

    status = resolve_delivery_status(
        post=post,
        schedule=schedule,
        publication=publication,
        now=now,
    )

    return {
        "status": status,
        "scheduled_at": (
            schedule.release_on.isoformat()
            if schedule is not None
            else None
        ),
        "publication": (
            build_publication_state(
                post=post,
                publication=publication,
                delivery_status=status,
            )
            if publication is not None
            else None
        ),
    }


def resolve_delivery_status(
    *,
    post,
    schedule,
    publication,
    now,
) -> str:

    # Publication state takes precedence over submission state.
    if publication is not None:

        if (
            publication.status == PublicationStatus.PENDING
            and publication.next_attempt_at is not None
        ):
            return "RETRYING"

        return publication.status

    if post.status == PostStatus.DRAFT:
        return "DRAFT"

    if schedule is not None:

        if schedule.status == ScheduleStatus.CANCELLED:
            return "CANCELLED"

        if (
            schedule.status == ScheduleStatus.PENDING
            and schedule.release_on > now
        ):
            return "SCHEDULED"

        return "QUEUED"

    # Legacy or inconsistent records must not be presented
    # as successfully published without publication evidence.
    if (
        post.status == PostStatus.PUBLISHED
        or post.connection_id is None
    ):
        return "NEEDS_REVIEW"

    return "QUEUED"


def build_publication_state(
    *,
    post,
    publication,
    delivery_status,
) -> dict:

    attempts = publication.delivery_attempts

    latest_attempt = attempts[0] if attempts else None

    external_post_id = None
    external_url = None
    error_code = None

    if publication.status == PublicationStatus.PUBLISHED:

        successful_attempt = next(
            (
                attempt
                for attempt in attempts
                if attempt.status == "SUCCEEDED"
            ),
            None,
        )

        if successful_attempt is not None:
            external_post_id = (
                successful_attempt.external_post_id
            )

        if (
            post.type == PostType.X
            and external_post_id
            and external_post_id.isascii()
            and external_post_id.isdigit()
        ):
            external_url = (
                "https://x.com/i/web/status/"
                f"{external_post_id}"
            )

    if (
        delivery_status in {"FAILED", "UNKNOWN", "RETRYING"}
        and latest_attempt is not None
    ):
        error_code = latest_attempt.error_code

    return {
        "id": str(publication.id),
        "status": publication.status,
        "attempt_count": len(attempts),
        "external_post_id": external_post_id,
        "external_url": external_url,
        "error_code": error_code,
        "next_attempt_at": (
            publication.next_attempt_at.isoformat()
            if publication.next_attempt_at is not None
            else None
        ),
    }
