from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
import re

from publishing.ports.errors import PublicationFailureType


class RetryDecision(StrEnum):
    ALLOWED = "ALLOWED"
    FAILURE_NOT_RETRYABLE = "FAILURE_NOT_RETRYABLE"
    ATTEMPTS_EXHAUSTED = "ATTEMPTS_EXHAUSTED"
    RETRY_WINDOW_EXPIRED = "RETRY_WINDOW_EXPIRED"


@dataclass(frozen=True, kw_only=True)
class RetryPolicy:
    max_attempts: int = 4
    retry_window: timedelta = timedelta(hours=24)

    def evaluate(
        self,
        *,
        failure_type: PublicationFailureType,
        attempts_started: int,
        first_attempt_at: datetime,
        proposed_retry_at: datetime,
    ) -> RetryDecision:

        # TODO 1:
        # Determine whether the failure is retryable.
        if failure_type != PublicationFailureType.TRANSIENT:
            return RetryDecision.FAILURE_NOT_RETRYABLE

        # TODO 2:
        # Determine whether the attempt budget is exhausted.
        if attempts_started >= self.max_attempts:
            return RetryDecision.ATTEMPTS_EXHAUSTED

        # TODO 3:
        # Calculate the retry deadline and determine
        # whether the proposed retry falls within it.
        deadline = first_attempt_at + self.retry_window

        if proposed_retry_at >= deadline:
            return RetryDecision.RETRY_WINDOW_EXPIRED



        # TODO 4:
        # Return the appropriate decision if all
        # requirements are satisfied.
        return RetryDecision.ALLOWED