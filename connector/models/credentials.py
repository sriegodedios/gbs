from django.db import models
from core.models import PrimaryModel
from encrypted_fields.fields import EncryptedTextField
from .connections import Connections


class Credentials(PrimaryModel):
    connection = models.OneToOneField(
        Connections,
        on_delete=models.CASCADE,
        related_name="credentials"
    )

    access_token = EncryptedTextField(editable=False)

    refresh_token = EncryptedTextField(
        null=True,
        blank=True,
        editable=False
    )

    token_type = models.CharField(
        max_length=32,
        default="Bearer"
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True
    )

    scopes = models.JSONField(default=list, blank=True)
    legacy_scope = models.TextField(default="", blank=True, editable=False)
