from uuid import UUID, uuid4

from django.db import transaction
from django.utils import timezone

from publishing.models import Publication, PublicationAttempt, PublicationStatus
from publishing.state_machine import validate_transition


@transaction.atomic(durable=True)
def claim_publication(
    publication_id: UUID,
) -> UUID | None:

    claim_token = uuid4()
    now = timezone.now()

    updated = Publication.objects.filter(
        id=publication_id,
        status=PublicationStatus.PENDING,
        claim_token__isnull=True,
    ).update(
        status=PublicationStatus.PROCESSING,
        claim_token=claim_token,
        claimed_at=now,
        updated_at=now,
    )

    if updated != 1:
        return None

    PublicationAttempt.objects.create(
        id=claim_token,
        publication_id=publication_id,
    )

    return claim_token



def complete_publication(
    publication_id: UUID,
    claim_token: UUID,
    target_status: PublicationStatus,
) -> bool:

    validate_transition(
        current_status=PublicationStatus.PROCESSING,
        target_status=target_status,
    )

    updated = Publication.objects.filter(
        id=publication_id,
        status=PublicationStatus.PROCESSING,
        claim_token=claim_token,
    ).update(
        status=target_status,
        claim_token=None,
        claimed_at=None,
        updated_at=timezone.now(),
    )

    return updated == 1
