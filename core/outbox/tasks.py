from celery import shared_task

from .dispatcher import dispatch_next_event


@shared_task(name="outbox.dispatch_events")
def dispatch_events(batch_size: int = 100):

    count = 0

    while count < batch_size:
        if not dispatch_next_event():
            break

        count += 1

    return count