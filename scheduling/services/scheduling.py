from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core.contracts.events import PublicationRequested
from core.outbox.services import record_event
from scheduling.models import Schedule, ScheduleStatus


def schedule_post(
    post_id: UUID,
    release_on: datetime | None = None,
) -> Schedule:

    schedule, _ = Schedule.objects.get_or_create(
        post_id=post_id,
        defaults={
            "release_on": release_on or timezone.now(),
        },
    )

    return schedule


@transaction.atomic
def dispatch_next_schedule() -> bool:

    pending = (
        Schedule.objects.select_for_update(skip_locked=True)
        .filter(
            status=ScheduleStatus.PENDING,
            release_on__lte=timezone.now(),
        )
        .order_by("release_on", "id")
        .first()
    )

    if pending is None:
        return False

    event = PublicationRequested(
        schedule_id=pending.id,
        post_id=pending.post_id,
    )

    record_event(
        event=event,
        requires_acknowledgment=True,
    )

    pending.status = ScheduleStatus.DISPATCHED
    pending.save(update_fields=["status", "updated_at"])

    return True
