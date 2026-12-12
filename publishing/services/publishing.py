import logging

from django.db import transaction

from core.contracts.events import (
    PublicationRequested,
    PublicationAccepted,
)
from core.outbox.services import record_event
from publishing.models import Publication


logger = logging.getLogger(__name__)


class PublicationConflictError(Exception):
    pass


@transaction.atomic
def accept_publication(
    event: PublicationRequested,
) -> Publication:

    existing = Publication.objects.filter(
        source_event_id=event.event_id,
    ).first()

    # TODO 1:
    # Reject an event whose original identity
    # is already associated with a different schedule.
    if existing is not None and existing.schedule_id != event.schedule_id:
        raise PublicationConflictError(
            f"Event {event.event_id} is already associated "
            f"with schedule {existing.schedule_id}, "
            f"not {event.schedule_id}."
        )

    publication, created = Publication.objects.get_or_create(
        schedule_id=event.schedule_id,
        defaults={
            "source_event_id": event.event_id,
            "post_id": event.post_id,
        },
    )

    # TODO 2:
    # Reject a publication whose post ID conflicts
    # with the incoming request.
    if publication.post_id != event.post_id:
        raise PublicationConflictError(
            f"Schedule {event.schedule_id} is associated "
            f"with post {publication.post_id}, "
            f"not {event.post_id}."
        )
        


    # TODO 3:
    # Log a warning when a different event represents
    # the same valid business operation.
    if not created and publication.source_event_id != event.event_id:
        logger.warning(
            "Semantic duplicate: schedule=%s, original_event=%s, incoming_event=%s",
            event.schedule_id,
            publication.source_event_id,
            event.event_id,
        )




    record_event(
        PublicationAccepted(
            source_event_id=event.event_id,
            publication_id=publication.id,
            post_id=publication.post_id,
        ),
        requires_acknowledgment=False,
    )

    return publication
