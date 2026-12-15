from uuid import UUID

from django.db import transaction
from django.utils import timezone

from publishing.models import (
    Publication,
    PublicationAttempt,
    PublicationAttemptStatus,
    PublicationStatus,
)

from publishing.policies.ownership import CLAIM_TIMEOUT
from publishing.ports.errors import PublicationFailureType
from publishing.services.claims import (
    ATTEMPT_OUTCOME_MAPPING,
    finalize_locked_publication,
)
from publishing.state_machine import validate_transition


def recover_abandoned_publications(
    *,
    batch_size: int = 100,
) -> int:

    if batch_size < 1:
        raise ValueError("Batch size must be positive.")

    cutoff = timezone.now() - CLAIM_TIMEOUT

    publication_ids = list(
        Publication.objects.filter(
            status=PublicationStatus.PROCESSING,
            claimed_at__lte=cutoff,
            claim_token__isnull=False,
        )
        .order_by("claimed_at", "id")
        .values_list("id", flat=True)[:batch_size]
    )

    recovered = 0

    for publication_id in publication_ids:
        if recover_publication(
            publication_id=publication_id,
        ):
            recovered += 1

    return recovered


@transaction.atomic(durable=True)
def recover_publication(
    *,
    publication_id: UUID,
) -> bool:

    cutoff = timezone.now() - CLAIM_TIMEOUT

    publication = (
        Publication.objects.select_for_update(
            skip_locked=True,
        )
        .filter(
            id=publication_id,
            status=PublicationStatus.PROCESSING,
            claimed_at__lte=cutoff,
            claim_token__isnull=False,
        )
        .first()
    )

    if publication is None:
        return False

    attempt = (
        PublicationAttempt.objects.select_for_update()
        .filter(
            id=publication.claim_token,
            publication_id=publication.id,
        )
        .first()
    )

    # IMPLEMENT RECOVERY DECISION LOGIC HERE.

    # Case 1 — Recorded result exists
    if (attempt is not None and 
        attempt.result_recorded_at is not None and 
        attempt.status in ATTEMPT_OUTCOME_MAPPING
        ):

        finalize_locked_publication(
            publication=publication,
            attempt=attempt,
        )
        return True

    #Case 2 - Proven unsent attempt
    if (attempt is not None and
        attempt.status == PublicationAttemptStatus.CLAIMED and 
        attempt.result_recorded_at is None and 
        attempt.send_tracking_enabled and
        attempt.send_authorized_at is None
    ):
        seal_unsent_attempt(
            attempt=attempt
        )

        finalize_locked_publication(
            publication=publication,
            attempt=attempt,
        )
        return True

    #Case 3 — Uncertain external outcome
    validate_transition(
        publication.status,
        PublicationStatus.UNKNOWN,
    )

    publication.status = PublicationStatus.UNKNOWN
    publication.claim_token = None
    publication.claimed_at = None
    publication.next_attempt_at = None

    publication.save(
        update_fields=[
            "status",
            "claim_token",
            "claimed_at",
            "next_attempt_at",
            "updated_at",
        ]
    )

    return True


def seal_unsent_attempt(
    *,
    attempt: PublicationAttempt,
) -> None:

    if (
        attempt.status != PublicationAttemptStatus.CLAIMED
        or attempt.result_recorded_at is not None
        or not attempt.send_tracking_enabled
        or attempt.send_authorized_at is not None
    ):
        raise ValueError(
            "Attempt cannot safely be sealed as unsent."
        )

    attempt.status = PublicationAttemptStatus.FAILED
    attempt.failure_type = PublicationFailureType.TRANSIENT
    attempt.error_code = "ABANDONED_BEFORE_SEND"
    attempt.external_post_id = None
    attempt.retry_after_seconds = None
    attempt.result_recorded_at = timezone.now()

    attempt.save(
        update_fields=[
            "status",
            "failure_type",
            "error_code",
            "external_post_id",
            "retry_after_seconds",
            "result_recorded_at",
            "updated_at",
        ]
    )
