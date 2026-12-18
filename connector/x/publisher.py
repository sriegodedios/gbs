from requests.exceptions import HTTPError, RequestException

from connector.models import Connections

from connector.services.credentials import (
    CredentialService,
    ConnectionInactive,
    ReauthorizationRequired,
)

from connector.x.client import (
    XClient,
    XUnexpectedResponseError,
)

from publishing.ports.publisher import (
    PublishRequest,
    PublishResult,
    SendAuthorizer,
)

from publishing.ports.errors import (
    PublisherError,
    PublicationFailureType,
)


class XPublisher:

    def __init__(
        self,
        credential_service: CredentialService,
        client: XClient,
    ):
        self.credential_service = credential_service
        self.client = client

    def publish(
        self,
        request: PublishRequest,
        *,
        authorize_send: SendAuthorizer,
    ) -> PublishResult:

        # Boundary 1: Credential retrieval
        try:
            access_token = (
                self.credential_service.get_access_token(
                    connection_id=request.connection_id,
                )
            )

        except (
            ConnectionInactive,
            ReauthorizationRequired,
            Connections.DoesNotExist,
        ) as exc:
            raise PublisherError(
                failure_type=PublicationFailureType.PERMANENT,
                error_code="CREDENTIALS_UNAVAILABLE",
                message="Connection requires corrective action.",
            ) from exc

        except HTTPError as exc:
            status = (
                exc.response.status_code
                if exc.response is not None
                else None
            )

            failure_type = (
                PublicationFailureType.PERMANENT
                if status in {400, 401, 403}
                else PublicationFailureType.TRANSIENT
            )

            raise PublisherError(
                failure_type=failure_type,
                error_code="CREDENTIAL_REFRESH_FAILED",
                message="Credential refresh failed.",
            ) from exc

        except RequestException as exc:
            raise PublisherError(
                failure_type=PublicationFailureType.TRANSIENT,
                error_code="CREDENTIAL_REQUEST_FAILED",
                message="Credential request failed.",
            ) from exc

        # Boundary 2: Media preparation.
        try:
            media_ids = tuple(
                self.client.upload_image(
                    access_token=access_token,
                    content=media.content,
                    mime_type=media.mime_type,
                )
                for media in request.media
            )

        except HTTPError as exc:
            raise self._translate_media_upload_http_error(exc) from exc

        except (RequestException, XUnexpectedResponseError) as exc:
            raise PublisherError(
                failure_type=PublicationFailureType.TRANSIENT,
                error_code="MEDIA_UPLOAD_RETRYABLE",
                message="Media upload could not be completed.",
            ) from exc

        except ValueError as exc:
            raise PublisherError(
                failure_type=PublicationFailureType.PERMANENT,
                error_code="INVALID_MEDIA",
                message="Media does not meet platform requirements.",
            ) from exc

        # Boundary 2: Durable send authorization.
        # Credentials must be available before authorization.
        authorize_send()

        # Boundary 3: External publication
        try:
            response = self.client.create_post(
                access_token=access_token,
                text=request.text,
                media_ids=media_ids,
            )

        except HTTPError as exc:
            raise self._translate_http_error(exc) from exc

        except (
            RequestException,
            XUnexpectedResponseError,
        ) as exc:
            raise PublisherError(
                failure_type=PublicationFailureType.AMBIGUOUS,
                error_code="PUBLICATION_OUTCOME_UNKNOWN",
                message="External publication outcome is unknown.",
            ) from exc

        # Validate external evidence.
        data = (
            response.get("data")
            if isinstance(response, dict)
            else None
        )

        external_post_id = (
            data.get("id")
            if isinstance(data, dict)
            else None
        )

        if (
            not isinstance(external_post_id, str)
            or not external_post_id.strip()
        ):
            raise PublisherError(
                failure_type=PublicationFailureType.AMBIGUOUS,
                error_code="INVALID_SUCCESS_RESPONSE",
                message="Response contains no valid post ID.",
            )

        return PublishResult(
            external_post_id=external_post_id,
        )

    def _translate_http_error(
        self,
        error: HTTPError,
    ) -> PublisherError:

        response = error.response

        status = (
            response.status_code
            if response is not None
            else None
        )

        problem_type = ""

        if status == 429:
            try:
                body = response.json()

                if isinstance(body, dict):
                    problem_type = str(body.get("type", ""))

            except ValueError:
                pass

        match status:
            case 400:
                return PublisherError(
                    failure_type=PublicationFailureType.PERMANENT,
                    error_code="INVALID_REQUEST",
                    message="The platform rejected the publication request.",
                )

            case 401:
                return PublisherError(
                    failure_type=PublicationFailureType.PERMANENT,
                    error_code="UNAUTHORIZED",
                    message="The account credentials are invalid.",
                )

            case 403:
                return PublisherError(
                    failure_type=PublicationFailureType.PERMANENT,
                    error_code="FORBIDDEN",
                    message="You are not allowed to make this type of request.",
                )

            case 429:
                if problem_type.endswith("/rate-limit-exceeded"):
                    return PublisherError(
                        failure_type=PublicationFailureType.TRANSIENT,
                        error_code="RATE_LIMITED",
                        message="Rate limit exceeded.",
                    )

                return PublisherError(
                    failure_type=PublicationFailureType.PERMANENT,
                    error_code="USAGE_LIMIT",
                    message="Usage limit or unclassified rate limit.",
                )

            case int() if 500 <= status <= 599:
                return PublisherError(
                    failure_type=PublicationFailureType.AMBIGUOUS,
                    error_code="SERVER_ERROR",
                    message="An error occurred on the platform server.",
                )

        return PublisherError(
            failure_type=PublicationFailureType.AMBIGUOUS,
            error_code="UNEXPECTED_RESPONSE",
            message="The platform returned an unexpected response.",
        )

    def _translate_media_upload_http_error(
        self,
        error: HTTPError,
    ) -> PublisherError:

        response = error.response

        status = (
            response.status_code
            if response is not None
            else None
        )

        retry_after_seconds = None

        if status == 429:
            classified = self._translate_http_error(error)

            failure_type = classified.failure_type
            retry_after_seconds = classified.retry_after_seconds

        elif (
            status is not None
            and 400 <= status < 500
            and status != 408
        ):
            failure_type = PublicationFailureType.PERMANENT

        else:
            failure_type = PublicationFailureType.TRANSIENT

        error_code = (
            "MEDIA_UPLOAD_REJECTED"
            if failure_type == PublicationFailureType.PERMANENT
            else "MEDIA_UPLOAD_RETRYABLE"
        )

        return PublisherError(
            failure_type=failure_type,
            error_code=error_code,
            message="Media upload failed.",
            retry_after_seconds=retry_after_seconds,
        )