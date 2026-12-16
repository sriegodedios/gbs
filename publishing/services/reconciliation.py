from uuid import UUID

from django.db import transaction

from publishing.models import (
    Publication,
    PublicationAttempt,
    PublicationAttemptStatus,
    PublicationStatus,
)
from publishing.ports.errors import PublicationFailureType
from publishing.state_machine import validate_transition


@transaction.atomic(durable=True)
def reconcile_unknown_publication(
    *,
    publication_id: UUID,
    attempt_id: UUID,
) -> bool:

    publication = (
        Publication.objects.select_for_update()
        .filter(
            id=publication_id,
            status=PublicationStatus.UNKNOWN,
            claim_token__isnull=True,
        )
        .first()
    )

    if publication is None:
        return False

    attempt = PublicationAttempt.objects.filter(
        id=attempt_id,
        publication_id=publication_id,
        result_recorded_at__isnull=False,
    ).first()

    if attempt is None:
        return False

    # Ensure all other attempts contain definitive
    # transient failure evidence.
    conflicting_attempts = (
        PublicationAttempt.objects.filter(
            publication_id=publication_id,
        )
        .exclude(id=attempt_id)
        .exclude(
            status=PublicationAttemptStatus.FAILED,
            failure_type=PublicationFailureType.TRANSIENT,
            external_post_id__isnull=True,
            result_recorded_at__isnull=False,
        )
        .exists()
    )

    if conflicting_attempts:
        return False

    # Determine whether the available evidence
    # resolves the uncertain publication outcome.
    if attempt.status == PublicationAttemptStatus.SUCCEEDED:

        if not attempt.external_post_id:
            return False

        if (
            attempt.send_tracking_enabled
            and attempt.send_authorized_at is None
        ):
            return False

        target_status = PublicationStatus.PUBLISHED

    elif attempt.status == PublicationAttemptStatus.FAILED:

        if attempt.external_post_id is not None:
            return False

        if attempt.failure_type not in (
            PublicationFailureType.TRANSIENT,
            PublicationFailureType.PERMANENT,
        ):
            return False

        target_status = PublicationStatus.FAILED

    else:
        return False

    validate_transition(
        publication.status,
        target_status,
    )

    publication.status = target_status
    publication.next_attempt_at = None

    publication.save(
        update_fields=[
            "status",
            "next_attempt_at",
            "updated_at",
        ]
    )

    return True
