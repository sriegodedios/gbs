from uuid import UUID
from django.core.exceptions import ObjectDoesNotExist

from posts.models import Posts, PostStatus, PostType
from posts.models.posts.x import XPostType

from core.contracts.queries.posts import (
    PublicationContent,
    PublicationContentUnavailableError,
)


def get_publication_content(
    post_id: UUID,
) -> PublicationContent:

    try:
        post = Posts.objects.select_related(
            "x_post",
        ).get(pk=post_id)

    except Posts.DoesNotExist as exc:
        raise PublicationContentUnavailableError(
            f"Post {post_id} does not exist."
        ) from exc

    if post.status != PostStatus.SUBMITTED:
        raise PublicationContentUnavailableError(
            f"Post {post_id} is not submitted."
        )

    # TODO 1:
    # Reject posts without a connection_id.
    if post.connection_id is None:
         raise PublicationContentUnavailableError(
                    f"Post {post.id} does not have a connection ID."
                )



    if post.type != PostType.X:
        raise PublicationContentUnavailableError(
            f"Platform {post.type} is not supported yet."
        )

    try:
        x_post = post.x_post

    except ObjectDoesNotExist as exc:
        raise PublicationContentUnavailableError(
            f"Post {post_id} has no X content."
        ) from exc

    if x_post.type != XPostType.TEXT:
        raise PublicationContentUnavailableError(
            "Only text publications are currently supported."
        )

    # TODO 2:
    # Construct and return PublicationContent.
    return PublicationContent(
       post_id=post.id,
       connection_id=post.connection_id,
       platform=post.type,
       text=x_post.body,
    )
