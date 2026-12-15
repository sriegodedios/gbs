from datetime import datetime, timedelta, timezone
from unittest import TestCase

from publishing.policies.backoff import BackoffPolicy
from publishing.policies.planner import plan_retry
from publishing.policies.retry import RetryDecision, RetryPolicy
from publishing.ports.errors import PublicationFailureType as Failure


class RetryTests(TestCase):
    def test_equal_jitter_and_cap(self):
        policy = BackoffPolicy()
        for attempts, sample, seconds in [(1, 0, 15), (2, 0.5, 45), (6, 1, 900), (6, 0, 450)]:
            with self.subTest(attempts=attempts, sample=sample):
                delay = policy.calculate_delay(attempts_started=attempts, random_sample=sample)
                self.assertEqual(delay, timedelta(seconds=seconds))

    def test_invalid_inputs(self):
        for count, sample, minimum in [(0, 1, 0), (1, -0.1, 0), (1, 1.1, 0), (1, 1, -1)]:
            with self.subTest(count=count, sample=sample, minimum=minimum):
                with self.assertRaises(ValueError):
                    BackoffPolicy().calculate_delay(
                        attempts_started=count, random_sample=sample, retry_after_seconds=minimum
                    )

    def test_only_allowed_retries_have_a_timestamp(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        now = start + timedelta(minutes=1)
        for failure, count, minimum, decision in [
            (Failure.TRANSIENT, 3, 150, RetryDecision.ALLOWED),
            (Failure.TRANSIENT, 4, 0, RetryDecision.ATTEMPTS_EXHAUSTED),
            (Failure.TRANSIENT, 1, 180, RetryDecision.RETRY_WINDOW_EXPIRED),
            (Failure.PERMANENT, 1, 0, RetryDecision.FAILURE_NOT_RETRYABLE),
            (Failure.AMBIGUOUS, 1, 0, RetryDecision.FAILURE_NOT_RETRYABLE),
        ]:
            with self.subTest(failure=failure, count=count):
                plan = plan_retry(
                    retry_policy=RetryPolicy(retry_window=timedelta(minutes=4)),
                    backoff_policy=BackoffPolicy(),
                    failure_type=failure,
                    attempts_started=count,
                    first_attempt_at=start,
                    now=now,
                    random_sample=1,
                    retry_after_seconds=minimum,
                )
                self.assertEqual(plan.decision, decision)
                expected = now + timedelta(seconds=150) if decision == RetryDecision.ALLOWED else None
                self.assertEqual(plan.next_attempt_at, expected)
