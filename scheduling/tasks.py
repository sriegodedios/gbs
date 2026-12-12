from celery import shared_task

from scheduling.services.scheduling import dispatch_next_schedule


@shared_task(name="scheduling.dispatch_schedules")
def dispatch_schedules(batch_size: int = 100) -> int:
    count = 0

    while count < batch_size:
        if not dispatch_next_schedule():
            break

        count += 1

    return count