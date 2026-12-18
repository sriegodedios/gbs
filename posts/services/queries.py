from uuid import UUID
from django.core.exceptions import ObjectDoesNotExist



from core.contracts.queries.posts import (
    PublicationContent,
    PublicationContentUnavailableError,
)
from posts.models import Posts, PostStatus, PostType
from posts.models.posts.x import XPostType
from posts.models.posts.x import (
    XPosts,
    XPostType,
    XMediaContainer,
    XMediaAttachment,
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

       # TODO 2:
    # Construct and return PublicationContent.
    return PublicationContent(
        post_id=post.id,
        connection_id=post.connection_id,
        platform=post.type,
        text=x_post.body,
        media_ids=get_x_media_ids(x_post),
    )

def get_x_media_ids(
    x_post: XPosts,
) -> tuple[UUID, ...]:

    # Reject unsupported publication types.
    if x_post.type not in (XPostType.TEXT, XPostType.IMAGE):
        raise PublicationContentUnavailableError(
            "Post type is not supported."
        )

    # Retrieve the media container.
    try:
        container = x_post.media_container

    except XMediaContainer.DoesNotExist as exc:
        if x_post.type == XPostType.TEXT:
            return ()

        raise PublicationContentUnavailableError(
            "Image post has no media container."
        ) from exc

    # Prevent silently dropping unsupported photo tags.
    if container.xmediatag_set.exists():
        raise PublicationContentUnavailableError(
            "Photo tagging is not yet supported."
        )

    # Handle text publications.
    if x_post.type == XPostType.TEXT:
        if container.attachments.exists():
            raise PublicationContentUnavailableError(
                "Text posts cannot contain attachments."
            )

        return ()

    # Retrieve ordered attachment metadata.
    attachments = tuple(
        container.attachments
        .order_by("position")
        .values_list("media_id", "position")[:5]
    )

    # Validate attachment count.
    if not 1 <= len(attachments) <= 4:
        raise PublicationContentUnavailableError(
            "Image posts require 1 to 4 attachments."
        )

    # Validate attachment positions.
    if any(
        position is None
        for _, position in attachments
    ):
        raise PublicationContentUnavailableError(
            "All attachments must have defined positions."
        )

    # Return ordered media UUIDs.
    return tuple(
        media_id
        for media_id, _ in attachments
    )