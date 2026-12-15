from dataclasses import dataclass
from datetime import timedelta
from random import random
from typing import final


@dataclass(frozen=True, kw_only=True)
class BackoffPolicy:
    base_delay_seconds: float = 30.0
    max_delay_seconds: float = 900.0

    def calculate_delay(
        self,
        *,
        attempts_started: int,
        random_sample: float,
        retry_after_seconds: int | None = None,
    ) -> timedelta:

        if attempts_started < 1:
            raise ValueError("Attempt count must be positive.")

        if not 0 <= random_sample <= 1:
            raise ValueError("Random sample must be between 0 and 1.")

        if retry_after_seconds is not None and retry_after_seconds < 0:
            raise ValueError("Retry delay cannot be negative.")

        # TODO 1:
        # Calculate the exponential backoff and apply
        # the maximum delay.
        base = self.base_delay_seconds * 2**(attempts_started-1)
        d = min(self.max_delay_seconds, base)

        # TODO 2:
        # Apply equal jitter to the calculated backoff.
        jittered_delay = (d / 2) + (d / 2) * random_sample

        # TODO 3:
        # Respect the provider-required minimum delay.
        final_delay = jittered_delay

        if retry_after_seconds is not None:
            final_delay = max(final_delay, retry_after_seconds)

        # TODO 4:
        # Return the final delay as a timedelta.
        return timedelta(seconds=final_delay)

     
