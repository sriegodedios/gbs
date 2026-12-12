from core.contracts.events import PublicationRequested
from publishing.services.publishing import accept_publication


def handle_publication_requested(
    event: PublicationRequested,
) -> None:
    accept_publication(event)