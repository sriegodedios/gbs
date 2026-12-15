from random import random
from uuid import UUID, uuid4

from django.db import transaction
from django.db.models import Count, Min
from django.utils import timezone

from publishing.models import (
    Publication,
    PublicationStatus,
    PublicationAttempt,
    PublicationAttemptStatus,
)

from publishing.policies.backoff import BackoffPolicy
from publishing.policies.retry import RetryPolicy, RetryDecision
from publishing.policies.planner import plan_retry
from publishing.ports.errors import PublicationFailureType
from publishing.state_machine import validate_transition


ATTEMPT_OUTCOME_MAPPING = {
    PublicationAttemptStatus.SUCCEEDED:
        PublicationStatus.PUBLISHED,

    PublicationAttemptStatus.FAILED:
        PublicationStatus.FAILED,

    PublicationAttemptStatus.UNKNOWN:
        PublicationStatus.UNKNOWN,
}


class PublicationEvidenceUnavailableError(Exception):
    pass


@transaction.atomic(durable=True)
def claim_publication(
    *,
    publication_id: UUID,
) -> UUID | None:

    publication = (
        Publication.objects.select_for_update()
        .filter(
            id=publication_id,
            status=PublicationStatus.PENDING,
            claim_token__isnull=True,
        )
        .first()
    )

    if publication is None:
        return None

    now = timezone.now()

    # Evaluate temporal eligibility for scheduled retries.
    if publication.next_attempt_at is not None:

        if publication.next_attempt_at > now:
            return None

        history = PublicationAttempt.objects.filter(
            publication_id=publication_id,
        ).aggregate(
            first_attempt_at=Min("created_at"),
        )

        first_attempt_at = history["first_attempt_at"]

        if first_attempt_at is None:
            raise PublicationEvidenceUnavailableError(
                "Scheduled retry has no attempt history."
            )

        retry_deadline = (
            first_attempt_at + RetryPolicy().retry_window
        )

        now = timezone.now()

        if now >= retry_deadline:
            validate_transition(
                publication.status,
                PublicationStatus.FAILED,
            )

            publication.status = PublicationStatus.FAILED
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

            return None

    # Acquire execution ownership.
    claim_token = uuid4()

    validate_transition(
        publication.status,
        PublicationStatus.PROCESSING,
    )

    publication.status = PublicationStatus.PROCESSING
    publication.claim_token = claim_token
    publication.claimed_at = now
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

    # Create a tracked execution attempt.
    PublicationAttempt.objects.create(
        id=claim_token,
        publication_id=publication_id,
        status=PublicationAttemptStatus.CLAIMED,
        send_tracking_enabled=True,
    )

    return claim_token


@transaction.atomic(durable=True)
def complete_publication(
    *,
    publication_id: UUID,
    claim_token: UUID,
) -> bool:

    publication = (
        Publication.objects.select_for_update()
        .filter(
            id=publication_id,
            status=PublicationStatus.PROCESSING,
            claim_token=claim_token,
        )
        .first()
    )

    if publication is None:
        return False

    attempt = PublicationAttempt.objects.filter(
        id=claim_token,
        publication_id=publication_id,
        result_recorded_at__isnull=False,
    ).first()

    if attempt is None:
        raise PublicationEvidenceUnavailableError(
            "Publication attempt evidence is unavailable."
        )

    finalize_locked_publication(
        publication=publication,
        attempt=attempt,
    )

    return True


def finalize_locked_publication(
    *,
    publication: Publication,
    attempt: PublicationAttempt,
) -> None:
    """
    Finalize a publication using recorded attempt evidence.

    The caller must hold the publication row lock
    inside an active database transaction.
    """

    if (
        publication.status != PublicationStatus.PROCESSING
        or attempt.publication_id != publication.id
        or attempt.id != publication.claim_token
        or attempt.result_recorded_at is None
        or attempt.status not in ATTEMPT_OUTCOME_MAPPING
    ):
        raise PublicationEvidenceUnavailableError(
            "Valid publication attempt evidence is unavailable."
        )

    target_status = ATTEMPT_OUTCOME_MAPPING[attempt.status]
    next_attempt_at = None

    # Evaluate retry eligibility.
    if (
        attempt.status == PublicationAttemptStatus.FAILED
        and attempt.failure_type == PublicationFailureType.TRANSIENT
    ):
        history = PublicationAttempt.objects.filter(
            publication_id=publication.id,
        ).aggregate(
            attempts_started=Count("id"),
            first_attempt_at=Min("created_at"),
        )

        retry_plan = plan_retry(
            retry_policy=RetryPolicy(),
            backoff_policy=BackoffPolicy(),
            failure_type=PublicationFailureType.TRANSIENT,
            attempts_started=history["attempts_started"],
            first_attempt_at=history["first_attempt_at"],
            now=timezone.now(),
            random_sample=random(),
            retry_after_seconds=attempt.retry_after_seconds,
        )

        if retry_plan.decision == RetryDecision.ALLOWED:
            target_status = PublicationStatus.PENDING
            next_attempt_at = retry_plan.next_attempt_at

    # Persist the resulting publication state.
    validate_transition(
        publication.status,
        target_status,
    )

    publication.status = target_status
    publication.next_attempt_at = next_attempt_at
    publication.claim_token = None
    publication.claimed_at = None

    publication.save(
        update_fields=[
            "status",
            "next_attempt_at",
            "claim_token",
            "claimed_at",
            "updated_at",
        ]
    )
