from django.db import transaction
from django.core.exceptions import ValidationError

from core.contracts.events import PostSubmitted
from core.outbox.services import record_event

from connector.services.connections import (
    ConnectionService,
    DestinationUnavailableError,
    AmbiguousDestinationError,
)

from posts.models import Posts, PostStatus


@transaction.atomic
def submit_post(post_id):

    post = Posts.objects.select_for_update().get(
        pk=post_id
    )

    if post.status != PostStatus.DRAFT:
        raise ValidationError(
            "Only draft posts can be submitted."
        )

    try:
        connection_id = (
            ConnectionService().resolve_active_connection_id(
                platform=post.type,
            )
        )

    except (
        DestinationUnavailableError,
        AmbiguousDestinationError,
    ) as exc:
        raise ValidationError(str(exc)) from exc

    post.connection_id = connection_id
    post.status = PostStatus.SUBMITTED

    post.save(
        update_fields=[
            "connection_id",
            "status",
            "updated_at",
        ]
    )

    event = PostSubmitted(post_id=post.pk)

    record_event(event)

    return post
