from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from publishing.models import Publication, PublicationStatus
from publishing.state_machine import validate_transition


def recover_abandoned_publications() -> int:

    validate_transition(
        current_status=PublicationStatus.PROCESSING,
        target_status=PublicationStatus.UNKNOWN,
    )

    now = timezone.now()

    cutoff = now - timedelta(
        seconds=settings.PUBLICATION_PROCESSING_TIMEOUT_SECONDS,
    )

    return Publication.objects.filter(
        status=PublicationStatus.PROCESSING,
        claimed_at__lte=cutoff,
        claim_token__isnull=False,
    ).update(
        status=PublicationStatus.UNKNOWN,
        claim_token=None,
        claimed_at=None,
        updated_at=now,
    )
