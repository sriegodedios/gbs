from collections.abc import Callable

from celery import shared_task

from .dispatcher import dispatch_next_event
from .reconciliation import reconcile_next_event


def process_batch(
    operation: Callable[[], bool],
    batch_size: int,
) -> int:
    count = 0

    while count < batch_size:
        if not operation():
            break

        count += 1

    return count


@shared_task(name="outbox.dispatch_events")
def dispatch_events(batch_size: int = 100) -> int:
    return process_batch(dispatch_next_event, batch_size)


@shared_task(name="outbox.reconcile_events")
def reconcile_events(batch_size: int = 100) -> int:
    return process_batch(reconcile_next_event, batch_size)
