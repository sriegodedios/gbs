import re

from celery import shared_task

from .dispatcher import dispatch_next_event
from .reconciliation import reconcile_next_event


@shared_task(name="outbox.dispatch_events")
def dispatch_events(batch_size: int = 100):

    count = 0

    while count < batch_size:
        if not dispatch_next_event():
            break

        count += 1

    return count

@shared_task(name="outbox.reconcile_events")
def reconcile_events(batch_size: int = 100) -> int:
    # Initialize the counter
    count = 0

    # Process overdue events up to the batch limit
    while count < batch_size:
        if not reconcile_next_event():
            break
        # Stop when no eligible event is available

        count += 1
        
    # Return the number of recovered events
    return count
