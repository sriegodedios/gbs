from django.db import models
from publishing.ports.errors import PublicationFailureType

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

    claim_token = models.UUIDField(
        null=True,
        blank=True,
        editable=False,
    )

    claimed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    next_attempt_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        indexes = [
            models.Index(fields=["status"]),
        ]

class PublicationAttemptStatus(models.TextChoices):
    CLAIMED = "CLAIMED", "Claimed"
    SUCCEEDED = "SUCCEEDED", "Succeeded"
    FAILED = "FAILED", "Failed"
    UNKNOWN = "UNKNOWN", "Unknown"


class PublicationAttempt(PrimaryModel):
    publication = models.ForeignKey(
        Publication,
        on_delete=models.PROTECT,
        related_name="attempts",
    )

    status = models.CharField(
        max_length=20,
        choices=PublicationAttemptStatus.choices,
        default=PublicationAttemptStatus.CLAIMED,
    )

    external_post_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    error_code = models.CharField(
        max_length=100,
        null=True,
        blank=True,
    )

    result_recorded_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    failure_type = models.CharField(
        max_length=20,
        choices=[
            (failure.value, failure.value)
            for failure in PublicationFailureType
        ],
        null=True,
        blank=True,
    )

    retry_after_seconds = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    send_authorized_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    send_tracking_enabled = models.BooleanField(
        default=False,
        editable=False,
    )


