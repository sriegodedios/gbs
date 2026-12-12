import uuid

from django.db import models
from core.models import PrimaryModel


class ScheduleStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    DISPATCHED = "DISPATCHED", "Dispatched"
    CANCELLED = "CANCELLED", "Cancelled"


class Schedule(PrimaryModel):

    post_id = models.UUIDField(unique=True)

    release_on = models.DateTimeField()

    status = models.CharField(
        max_length=20,
        choices=ScheduleStatus.choices,
        default=ScheduleStatus.PENDING,
    )

    class Meta:
        indexes = [
            models.Index(fields=["status", "release_on"]),
        ]