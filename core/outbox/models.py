from django.db import models


class OutboxEvent(models.Model):

    id = models.UUIDField(
        primary_key=True,
        editable=False,
    )

    event_type = models.CharField(max_length=255)

    payload = models.JSONField()

    occurred_at = models.DateTimeField()

    dispatched_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    acknowledged_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    requires_acknowledgment = models.BooleanField(
    )

    class Meta:
        indexes = [
            models.Index(
                fields=["created_at"],
                condition=models.Q(
                    dispatched_at__isnull=True,
                ),
                name="outbox_pending_idx",
            ),
            models.Index(
                fields=["dispatched_at"],
                condition=models.Q(
                    dispatched_at__isnull=False,
                    acknowledged_at__isnull=True,
                    requires_acknowledgment=True,
                ),
                name="outbox_unacknowledged_idx",
            ),
        ]