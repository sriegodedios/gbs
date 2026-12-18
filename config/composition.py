from uuid import UUID

from django.conf import settings

from connector.providers import get_publisher
from posts.services.queries import get_publication_content
from media.services.queries import read_media
from publishing.services.execution import execute_publication


def run_publication(
    publication_id: UUID,
) -> bool:

    return execute_publication(
        publication_id=publication_id,
        content_reader=get_publication_content,
        publisher_resolver=get_publisher,
        media_reader=read_media,
        max_media_bytes=settings.PUBLISHING_MAX_MEDIA_BYTES,
        max_media_items=settings.PUBLISHING_MAX_MEDIA_ITEMS,
    )