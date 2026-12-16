from connector.services.credentials import CredentialService
from connector.x.authorization import XAuthorizationProvider

from connector.x.client import XClient
from connector.x.publisher import XPublisher
from publishing.ports.publisher import Publisher

from publishing.ports.errors import (
    UnsupportedPublishingPlatformError,
)

def get_authorization_providers() -> dict:
    return {
        "x": XAuthorizationProvider(),
    }


def get_credential_service() -> CredentialService:

    return CredentialService(
        providers=get_authorization_providers()
    )

def get_publishing_providers() -> dict[str, Publisher]:
    credential_service = get_credential_service()

    return {
        "x": XPublisher(
            credential_service=credential_service,
            client=XClient(),
        ),
    }



def get_publisher(platform: str) -> Publisher:
    providers = get_publishing_providers()
    normalized_platform = platform.strip().lower()

    if normalized_platform not in providers:
        raise UnsupportedPublishingPlatformError(
            f"No publishing provider registered for {platform}."
        )

    return providers[normalized_platform]

