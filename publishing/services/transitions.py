from uuid import UUID

from django.utils import timezone

from publishing.models import Publication, PublicationStatus
from publishing.state_machine import validate_transition


def transition_publication(
    publication_id: UUID,
    expected_status: PublicationStatus,
    target_status: PublicationStatus,
) -> bool:

    validate_transition(
        current_status=expected_status,
        target_status=target_status,
    )

    updated = Publication.objects.filter(
        id=publication_id,
        status=expected_status,
    ).update(
        status=target_status,
        updated_at=timezone.now(),
    )

    return updated == 1
