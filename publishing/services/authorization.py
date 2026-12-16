from uuid import UUID

from django.db import transaction
from django.db.models import Count, Min
from django.utils import timezone

from publishing.models import (
    Publication,
    PublicationAttempt,
    PublicationAttemptStatus,
    PublicationStatus,
)

from publishing.policies.ownership import CLAIM_TIMEOUT
from publishing.policies.retry import RetryPolicy

from publishing.ports.errors import (
    PublisherError,
    PublicationFailureType,
)


@transaction.atomic(durable=True)
def authorize_publication_send(
    *,
    publication_id: UUID,
    claim_token: UUID,
) -> None:

    publication = (
        Publication.objects.select_for_update()
        .filter(
            id=publication_id,
            status=PublicationStatus.PROCESSING,
            claim_token=claim_token,
        )
        .first()
    )

    # Validate claim ownership.
    if publication is None or publication.claimed_at is None:
        raise PublisherError(
            failure_type=PublicationFailureType.PERMANENT,
            error_code="CLAIM_LOST",
            message="Publication claim is unavailable.",
        )

    # Verify that the active attempt exists and is unfinished.
    attempt_exists = PublicationAttempt.objects.filter(
        id=claim_token,
        publication_id=publication_id,
        status=PublicationAttemptStatus.CLAIMED,
        result_recorded_at__isnull=True,
    ).exists()

    if not attempt_exists:
        raise PublisherError(
            failure_type=PublicationFailureType.PERMANENT,
            error_code="ATTEMPT_EVIDENCE_UNAVAILABLE",
            message="Active attempt evidence is unavailable.",
        )

    # Retrieve publication history.
    history = PublicationAttempt.objects.filter(
        publication_id=publication_id,
    ).aggregate(
        attempts_started=Count("id"),
        first_attempt_at=Min("created_at"),
    )

    now = timezone.now()

    # Enforce the current attempt's execution lease.
    lease_expiration = publication.claimed_at + CLAIM_TIMEOUT

    if now >= lease_expiration:
        raise PublisherError(
            failure_type=PublicationFailureType.TRANSIENT,
            error_code="CLAIM_EXPIRED",
            message="Execution lease expired.",
        )

    # Validate historical evidence.
    if (
        history["attempts_started"] < 1
        or history["first_attempt_at"] is None
    ):
        raise PublisherError(
            failure_type=PublicationFailureType.PERMANENT,
            error_code="ATTEMPT_HISTORY_UNAVAILABLE",
            message="Missing attempt history.",
        )

    # Enforce the publication's absolute retry deadline.
    if history["attempts_started"] > 1:
        retry_deadline = (
            history["first_attempt_at"]
            + RetryPolicy().retry_window
        )

        if now >= retry_deadline:
            raise PublisherError(
                failure_type=PublicationFailureType.PERMANENT,
                error_code="RETRY_WINDOW_EXPIRED",
                message="Absolute retry deadline exceeded.",
            )

    # Persist durable send authorization.
    # This applies to both initial attempts and retries.
    authorized_at = timezone.now()

    updated = PublicationAttempt.objects.filter(
        id=claim_token,
        publication_id=publication_id,
        status=PublicationAttemptStatus.CLAIMED,
        result_recorded_at__isnull=True,
        send_tracking_enabled=True,
        send_authorized_at__isnull=True,
    ).update(
        send_authorized_at=authorized_at,
        updated_at=authorized_at,
    )

    if updated != 1:
        raise PublisherError(
            failure_type=PublicationFailureType.AMBIGUOUS,
            error_code="SEND_AUTHORIZATION_UNAVAILABLE",
            message="Unable to establish a new send authorization.",
        )

    # Returning normally authorizes the request.
