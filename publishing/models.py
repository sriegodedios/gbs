from django.db import models

from core.models import PrimaryModel


class PublicationStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PROCESSING = "PROCESSING", "Processing"
    PUBLISHED = "PUBLISHED", "Published"
    FAILED = "FAILED", "Failed"
    UNKNOWN = "UNKNOWN", "Unknown"


class Publication(PrimaryModel):
    source_event_id = models.UUIDField(unique=True)
    schedule_id = models.UUIDField(unique=True)
    post_id = models.UUIDField()

    status = models.CharField(
        max_length=20,
        choices=PublicationStatus.choices,
        default=PublicationStatus.PENDING,
    )

    class Meta:
        indexes = [
            models.Index(fields=["status"]),
        ]
