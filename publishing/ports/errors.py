from enum import StrEnum


class PublicationFailureType(StrEnum):
    TRANSIENT = "TRANSIENT"
    PERMANENT = "PERMANENT"
    AMBIGUOUS = "AMBIGUOUS"



class PublisherError(Exception):

    def __init__(
        self,
        failure_type: PublicationFailureType,
        error_code: str,
        message: str,
        *,
        retry_after_seconds: int | None = None,
    ):
        super().__init__(message)

        self.failure_type = failure_type
        self.error_code = error_code
        self.retry_after_seconds = retry_after_seconds

class UnsupportedPublishingPlatformError(Exception):
    pass