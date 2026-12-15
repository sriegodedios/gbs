from uuid import UUID

from connector.providers import get_publisher
from posts.services.queries import get_publication_content
from publishing.services.execution import execute_publication


def run_publication(
    publication_id: UUID,
) -> bool:

    return execute_publication(
        publication_id=publication_id,
        content_reader=get_publication_content,
        publisher_resolver=get_publisher,
    )
