from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from connector.models import Connections, Credentials

from uuid import UUID


class DestinationUnavailableError(Exception):
    pass


class AmbiguousDestinationError(Exception):
    pass


class ConnectionService:

    @transaction.atomic
    def connect(
        self,
        *,
        provider: str,
        external_id: str,
        username: str,
        name: str,
        tokens: dict,
        scopes: list[str],
        connected_by,
        profile_image_url: str = "",
    ) -> Connections:

        connection, _ = Connections.objects.update_or_create(
            platform=provider,
            external_id=external_id,
            defaults={
                "username": username,
                "active": True,
                "profile_image_url": profile_image_url,
            },
        )

        Credentials.objects.update_or_create(
            connection=connection,
            defaults={
                "access_token": tokens["access_token"],
                "refresh_token": tokens.get("refresh_token"),
                "expires_at": timezone.now() + timedelta(
                    seconds=int(tokens["expires_in"])
                ),
                "scopes": scopes,
            },
        )

        return connection


    def resolve_active_connection_id(
        self,
        *,
        platform: str,
    ) -> UUID:

        normalized_platform = platform.strip().lower()

        try:
            return Connections.objects.values_list(
                "id",
                flat=True,
            ).get(
                platform__iexact=normalized_platform,
                active=True,
            )

        except Connections.DoesNotExist as exc:
            raise DestinationUnavailableError(
                f"No active connection for {platform}."
            ) from exc

        except Connections.MultipleObjectsReturned as exc:
            raise AmbiguousDestinationError(
                f"Multiple active connections for {platform}."
            ) from exc


