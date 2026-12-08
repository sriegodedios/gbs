from datetime import datetime
from uuid import UUID

from django.utils import timezone

from scheduling.models import Schedule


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