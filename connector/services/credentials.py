from datetime import timedelta

from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from connector.models import Connections, Credentials


class ConnectionInactive(Exception):
    pass


class ReauthorizationRequired(Exception):
    pass


class CredentialService:

    REFRESH_BUFFER = timedelta(minutes=5)

    def __init__(self, providers: dict):
        self.providers = providers

    @transaction.atomic
    def get_access_token(self, *, connection_id) -> str:

        connection = Connections.objects.select_for_update().get(
            pk=connection_id
        )

        if not connection.active:
            raise ConnectionInactive()

        try:
            credential = Credentials.objects.get(
                connection=connection
            )
        except Credentials.DoesNotExist:
            raise ReauthorizationRequired()

        if (
            credential.access_token
            and credential.expires_at
            and credential.expires_at
            > timezone.now() + self.REFRESH_BUFFER
        ):
            return credential.access_token

        return self._refresh(connection, credential)

    def _refresh(self, connection, credential) -> str:

        if not credential.refresh_token:
            raise ReauthorizationRequired()

        normalized_platform = connection.platform.strip().lower()

        provider = self.providers.get(normalized_platform)

        if provider is None:
            raise ImproperlyConfigured(
                "No authorization provider registered "
                "for the connection platform."
            )

        tokens = provider.refresh_token(
            refresh_token=credential.refresh_token,
        )

        credential.access_token = tokens["access_token"]

        credential.refresh_token = tokens.get(
            "refresh_token",
            credential.refresh_token,
        )

        credential.expires_at = timezone.now() + timedelta(
            seconds=int(tokens["expires_in"])
        )

        credential.scopes = tokens.get(
            "scopes",
            credential.scopes,
        )

        credential.save()

        return credential.access_token
