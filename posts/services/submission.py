from django.db import transaction
from django.core.exceptions import ValidationError

from core.contracts.events import PostSubmitted
from core.outbox.services import record_event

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

    post.status = PostStatus.SUBMITTED
    post.save(update_fields=["status"])

    event = PostSubmitted(post_id=post.pk)

    record_event(event)

    return post