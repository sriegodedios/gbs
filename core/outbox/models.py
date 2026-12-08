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

    class Meta:
        indexes = [
            models.Index(
                fields=["dispatched_at", "created_at"]
            ),
        ]