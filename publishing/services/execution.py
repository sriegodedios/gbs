import logging
from uuid import UUID

from core.contracts.queries.posts import (
    PublicationContentUnavailableError,
)

from publishing.models import (
    Publication,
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

from publishing.services.claims import (
    claim_publication,
    complete_publication,
)

from functools import partial

from publishing.services.authorization import (
    authorize_publication_send,
)

from publishing.services.results import record_attempt_result


logger = logging.getLogger(__name__)


def execute_publication(
    publication_id: UUID,
    *,
    content_reader: PublicationContentReader,
    publisher_resolver: PublisherResolver,
) -> bool:

    claim_token = claim_publication(
        publication_id=publication_id,
    )

    if claim_token is None:
        return False

    # Boundary 1: Preparation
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

        request = PublishRequest(
            connection_id=publication_content.connection_id,
            text=publication_content.text,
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

    # Boundary 2: External execution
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

    # Boundary 3: Successful finalization
    return _finalize_attempt(
        publication_id=publication_id,
        claim_token=claim_token,
        status=PublicationAttemptStatus.SUCCEEDED,
        external_post_id=result.external_post_id,
    )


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

    record_attempt_result(
        publication_id=publication_id,
        attempt_id=claim_token,
        status=status,
        external_post_id=external_post_id,
        error_code=error_code,
        failure_type=failure_type,
        retry_after_seconds=retry_after_seconds,
    )

    return complete_publication(
        publication_id=publication_id,
        claim_token=claim_token,
    )
