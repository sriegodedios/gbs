from django.db import transaction
from django.core.exceptions import ValidationError

from core.contracts.events import PostSubmitted
from core.outbox.services import record_event

from posts.models import Posts, PostStatus, PostType

from posts.models.posts.x import XPosts
from posts.services.queries import get_x_media_ids

from core.contracts.queries.posts import (
    PublicationContentUnavailableError,
)


from connector.services.connections import (
    ConnectionService,
    DestinationUnavailableError,
    AmbiguousDestinationError,
)



@transaction.atomic
def submit_post(post_id):

    post = Posts.objects.select_for_update().get(
        pk=post_id,
    )

    if post.status != PostStatus.DRAFT:
        raise ValidationError(
            "Only draft posts can be submitted."
        )

    # Resolve the destination account.
    try:
        connection_id = (
            ConnectionService().resolve_active_connection_id(
                platform=post.type,
            )
        )

    except DestinationUnavailableError as exc:
        raise ValidationError(
            "No active connection exists for this platform."
        ) from exc

    except AmbiguousDestinationError as exc:
        raise ValidationError(
            "Multiple active connections exist for this platform."
        ) from exc

    if post.type != PostType.X:
        raise ValidationError(
            "Publishing is not supported for this platform."
        )

    try:
        x_post = post.x_post

    except XPosts.DoesNotExist as exc:
        raise ValidationError(
            "Post content is required."
        ) from exc

    try:
        media_ids = get_x_media_ids(x_post)

    except PublicationContentUnavailableError as exc:
        raise ValidationError(str(exc)) from exc

    if not x_post.body.strip() and not media_ids:
        raise ValidationError(
            "A post requires text or media."
        )

    # Persist the destination and submission state.
    post.connection_id = connection_id
    post.status = PostStatus.SUBMITTED

    post.save(
        update_fields=[
            "connection_id",
            "status",
            "updated_at",
        ],
    )

    # Record the submission event.
    event = PostSubmitted(post_id=post.pk)

    record_event(event)

    return post
