from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from connector.models import Connections, Credentials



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
