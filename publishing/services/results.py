from uuid import UUID

from django.db import transaction
from django.utils import timezone

from publishing.models import (
    PublicationAttempt,
    PublicationAttemptStatus,
)

from publishing.ports.errors import PublicationFailureType


class AttemptResultConflictError(Exception):
    pass


@transaction.atomic(durable=True)
def record_attempt_result(
    *,
    publication_id: UUID,
    attempt_id: UUID,
    status: PublicationAttemptStatus,
    external_post_id: str | None = None,
    error_code: str | None = None,
    failure_type: PublicationFailureType | None = None,
    retry_after_seconds: int | None = None,
) -> bool:

    if status not in {
        PublicationAttemptStatus.SUCCEEDED,
        PublicationAttemptStatus.FAILED,
        PublicationAttemptStatus.UNKNOWN,
    }:
        raise ValueError("Invalid attempt result status")

    if status == PublicationAttemptStatus.SUCCEEDED:
        if not external_post_id or error_code is not None:
            raise ValueError("Invalid success evidence")
    elif external_post_id is not None:
        raise ValueError("Unexpected external post ID")


    ## Validate failure type and retry delay based on status
    if failure_type is not None:
        if status == PublicationAttemptStatus.SUCCEEDED:
            raise ValueError(
                "Successful attempts cannot contain a failure type."
            )

        if status == PublicationAttemptStatus.UNKNOWN:
            if failure_type != PublicationFailureType.AMBIGUOUS:
                raise ValueError(
                    "Unknown outcomes require ambiguous failure classification."
                )

        if status == PublicationAttemptStatus.FAILED:
            if failure_type == PublicationFailureType.AMBIGUOUS:
                raise ValueError(
                    "Ambiguous failures must have an unknown outcome."
                )

    if retry_after_seconds is not None:
        if retry_after_seconds < 0:
            raise ValueError("Retry delay cannot be negative.")

        if failure_type != PublicationFailureType.TRANSIENT:
            raise ValueError(
                "Retry delays require a transient failure."
            )


    ### Attempt result recording logic
    now = timezone.now()

    updated = PublicationAttempt.objects.filter(
        id=attempt_id,
        publication_id=publication_id,
        status=PublicationAttemptStatus.CLAIMED,
        result_recorded_at__isnull=True,
    ).update(
        status=status,
        external_post_id=external_post_id,
        error_code=error_code,
        result_recorded_at=now,
        updated_at=now,
        failure_type=failure_type,
        retry_after_seconds=retry_after_seconds,
    )

    if updated == 1:
        return True

    existing = PublicationAttempt.objects.get(
        id=attempt_id,
        publication_id=publication_id,
    )

    # TODO 1:
    # Determine whether the existing recorded evidence
    # exactly matches the incoming evidence.
    #
    # If it matches, return False.

    if (
        existing.status == status and 
        existing.external_post_id == external_post_id and 
        existing.error_code == error_code and 
        existing.result_recorded_at != None and 
        existing.failure_type == failure_type and 
        existing.retry_after_seconds == retry_after_seconds
    ):

        return False

    # TODO 2:
    # Otherwise raise AttemptResultConflictError.
    raise AttemptResultConflictError(
        f"Conflicting result received for publication attempt "
        f"{attempt_id}. Previously recorded evidence cannot "
        f"be overwritten."
    )
