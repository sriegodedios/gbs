from collections.abc import Callable
from uuid import UUID

from core.contracts.queries.posts import PublicationContent
from publishing.ports.publisher import Publisher


PublicationRunner = Callable[[UUID], bool]

PublicationContentReader = Callable[
    [UUID],
    PublicationContent,
]

PublisherResolver = Callable[
    [str],
    Publisher,
]
