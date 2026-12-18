import logging

from functools import partial
from uuid import UUID

from core.contracts.queries.posts import (
    PublicationContentUnavailableError,
)

from publishing.models import (
    Publication,
    PublicationAttempt,
    PublicationAttemptStatus,
)

from publishing.ports.dependencies import (
    PublicationContentReader,
    PublisherResolver,
)

from publishing.ports.errors import (
    PublisherError,
    PublicationFailureType,
    UnsupportedPublishingPlatformError,
)

from publishing.ports.publisher import PublishRequest

from publishing.services.authorization import (
    authorize_publication_send,
)

from publishing.services.claims import (
    claim_publication,
    complete_publication,
)

from publishing.services.results import (
    record_attempt_result,
    AttemptResultConflictError,
)

from publishing.services.reconciliation import (
    reconcile_unknown_publication,
)

from core.contracts.queries.media import (
    MediaContentUnavailableError,
    MediaTooLargeError,
    MediaIntegrityError,
    MediaStorageUnavailableError,
)

from publishing.ports.dependencies import (
    PublicationContentReader,
    PublisherResolver,
    MediaReader,
)

logger = logging.getLogger(__name__)


PRE_SEND_FAILURE_CODES = frozenset({
    "CLAIM_LOST",
    "CLAIM_EXPIRED",
    "RETRY_WINDOW_EXPIRED",
    "CONTENT_UNAVAILABLE",
    "UNSUPPORTED_PLATFORM",
    "UNEXPECTED_PREPARATION_ERROR",
    "CREDENTIALS_UNAVAILABLE",
    "CREDENTIAL_REFRESH_FAILED",
    "CREDENTIAL_REQUEST_FAILED",
    "PLATFORM_MISMATCH",
    "MEDIA_UPLOAD_REJECTED",
    "MEDIA_UPLOAD_RETRYABLE",
    "INVALID_MEDIA",
})


def execute_publication(
    publication_id: UUID,
    *,
    content_reader: PublicationContentReader,
    publisher_resolver: PublisherResolver,
    media_reader: MediaReader,
    max_media_bytes: int,
    max_media_items: int,
) -> bool:

    claim_token = claim_publication(
        publication_id=publication_id,
    )

    if claim_token is None:
        return False

    # Boundary 1: Preparation.
    try:
        publication = Publication.objects.get(
            pk=publication_id,
        )

        publication_content = content_reader(
            publication.post_id,
        )

        publisher = publisher_resolver(
            publication_content.platform,
        )

        if len(publication_content.media_ids) > max_media_items:
            raise PublicationContentUnavailableError(
                "Publication exceeds the media attachment limit."
            )

        media_payloads = tuple(
            media_reader(
                media_id,
                max_bytes=max_media_bytes,
            )
            for media_id in publication_content.media_ids
        )

        request = PublishRequest(
            connection_id=publication_content.connection_id,
            text=publication_content.text,
            media=media_payloads,
        )

    except PublicationContentUnavailableError:
        return _finalize_attempt(
            publication_id=publication_id,
            claim_token=claim_token,
            status=PublicationAttemptStatus.FAILED,
            error_code="CONTENT_UNAVAILABLE",
        )

    except UnsupportedPublishingPlatformError:
        return _finalize_attempt(
            publication_id=publication_id,
            claim_token=claim_token,
            status=PublicationAttemptStatus.FAILED,
            error_code="UNSUPPORTED_PLATFORM",
        )

    except Exception as exc:
        logger.error(
            "Unexpected preparation failure: "
            "publication_id=%s attempt_id=%s exception_type=%s",
            publication_id,
            claim_token,
            type(exc).__name__,
        )

        return _finalize_attempt(
            publication_id=publication_id,
            claim_token=claim_token,
            status=PublicationAttemptStatus.FAILED,
            error_code="UNEXPECTED_PREPARATION_ERROR",
        )

    # Boundary 2: External execution.
    try:
        result = publisher.publish(
            request,
            authorize_send=partial(
                authorize_publication_send,
                publication_id=publication_id,
                claim_token=claim_token,
            ),
        )

    except PublisherError as exc:
        if exc.failure_type == PublicationFailureType.AMBIGUOUS:
            attempt_status = PublicationAttemptStatus.UNKNOWN
        else:
            attempt_status = PublicationAttemptStatus.FAILED

        

        return _finalize_attempt(
            publication_id=publication_id,
            claim_token=claim_token,
            status=attempt_status,
            error_code=exc.error_code,
            failure_type=exc.failure_type,
            retry_after_seconds=exc.retry_after_seconds,
        )

    except Exception as exc:
        logger.error(
            "Unexpected execution failure: "
            "publication_id=%s attempt_id=%s exception_type=%s",
            publication_id,
            claim_token,
            type(exc).__name__,
        )

        return _finalize_attempt(
            publication_id=publication_id,
            claim_token=claim_token,
            status=PublicationAttemptStatus.UNKNOWN,
            error_code="UNEXPECTED_EXECUTION_ERROR",
        )
        

    # Boundary 3: Successful finalization.
    return _finalize_attempt(
        publication_id=publication_id,
        claim_token=claim_token,
        status=PublicationAttemptStatus.SUCCEEDED,
        external_post_id=result.external_post_id,
    )


def is_expected_stale_result(
    *,
    publication_id: UUID,
    attempt_id: UUID,
    status: PublicationAttemptStatus,
    error_code: str | None,
) -> bool:

    if status != PublicationAttemptStatus.FAILED:
        return False

    if error_code not in PRE_SEND_FAILURE_CODES:
        return False

    return PublicationAttempt.objects.filter(
        id=attempt_id,
        publication_id=publication_id,
        status=PublicationAttemptStatus.FAILED,
        failure_type=PublicationFailureType.TRANSIENT,
        error_code="ABANDONED_BEFORE_SEND",
        send_tracking_enabled=True,
        send_authorized_at__isnull=True,
        result_recorded_at__isnull=False,
    ).exists()


def _finalize_attempt(
    *,
    publication_id: UUID,
    claim_token: UUID,
    status: PublicationAttemptStatus,
    external_post_id: str | None = None,
    error_code: str | None = None,
    failure_type: PublicationFailureType | None = None,
    retry_after_seconds: int | None = None,
) -> bool:

    try:
        record_attempt_result(
            publication_id=publication_id,
            attempt_id=claim_token,
            status=status,
            external_post_id=external_post_id,
            error_code=error_code,
            failure_type=failure_type,
            retry_after_seconds=retry_after_seconds,
        )

    except AttemptResultConflictError:
        if (
            external_post_id is None
            and is_expected_stale_result(
                publication_id=publication_id,
                attempt_id=claim_token,
                status=status,
                error_code=error_code,
            )
        ):
            logger.info(
                "Ignoring stale execution result: "
                "publication_id=%s attempt_id=%s error_code=%s",
                publication_id,
                claim_token,
                error_code,
            )

            return False

        raise

    completed = complete_publication(
        publication_id=publication_id,
        claim_token=claim_token,
    )

    if completed:
        return True

    return reconcile_unknown_publication(
        publication_id=publication_id,
        attempt_id=claim_token,
    )
