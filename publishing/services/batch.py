from django.db.models import Q
from django.utils import timezone

from time import monotonic

from publishing.models import (
    Publication,
    PublicationStatus,
)

from publishing.ports.dependencies import (
    PublicationRunner,
)




def process_publication_batch(
    *,
    runner: PublicationRunner,
    batch_size: int = 10,
    time_budget_seconds: float = 30.0,
) -> int:

    if batch_size <= 0 or time_budget_seconds <= 0:
        raise ValueError("Batch limits must be positive.")

    started_at = monotonic()

    publication_ids = list(
        Publication.objects.filter(
            status=PublicationStatus.PENDING,
        )
        .filter(
            Q(next_attempt_at__isnull=True)
            | Q(next_attempt_at__lte=timezone.now())
        )
        .order_by("created_at", "id")
        .values_list("id", flat=True)[:batch_size]
    )

    processed = 0

    for publication_id in publication_ids:


        # Calculate the elapsed time.
        elapsed = monotonic() - started_at
        
        # Stop processing if the time budget
        # has been reached.
        if elapsed >= time_budget_seconds:
            break

        # Invoke the runner and increment processed.
        runner(publication_id)
        processed += 1

    return processed
