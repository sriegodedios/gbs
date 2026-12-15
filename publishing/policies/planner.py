from dataclasses import dataclass
from datetime import datetime

from publishing.policies.backoff import BackoffPolicy

from publishing.policies.retry import (
    RetryPolicy,
    RetryDecision,
)

from publishing.ports.errors import PublicationFailureType


@dataclass(frozen=True, kw_only=True)
class RetryPlan:
    decision: RetryDecision
    next_attempt_at: datetime | None = None


def plan_retry(
    *,
    retry_policy: RetryPolicy,
    backoff_policy: BackoffPolicy,
    failure_type: PublicationFailureType,
    attempts_started: int,
    first_attempt_at: datetime,
    now: datetime,
    random_sample: float,
    retry_after_seconds: int | None = None,
) -> RetryPlan:

    if failure_type != PublicationFailureType.TRANSIENT:
        return RetryPlan(
            decision=RetryDecision.FAILURE_NOT_RETRYABLE,
        )

    # TODO 1:
    # Invoke BackoffPolicy to obtain the delay.
    delay = backoff_policy.calculate_delay(
        attempts_started=attempts_started,
        random_sample=random_sample,
        retry_after_seconds=retry_after_seconds,
    )

    # TODO 2:
    # Calculate the proposed retry timestamp.
    proposed_retry_at = now + delay

    # TODO 3:
    # Invoke RetryPolicy to evaluate eligibility.
    retry_decision = retry_policy.evaluate(
        failure_type=failure_type,
        attempts_started=attempts_started,
        first_attempt_at=first_attempt_at,
        proposed_retry_at=proposed_retry_at,
    )

    # TODO 4:
    # Return a RetryPlan with the appropriate decision
    # and include the timestamp only if retry is allowed.
    retry_timestamp = None

    if retry_decision == RetryDecision.ALLOWED:
        retry_timestamp = proposed_retry_at

    return RetryPlan(
        decision=retry_decision,
        next_attempt_at=retry_timestamp
    )


