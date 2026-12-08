from connector.services.credentials import CredentialService
from connector.x.authorization import XAuthorizationProvider

def get_authorization_providers() -> dict:
    return {
        "x": XAuthorizationProvider(),
    }


def get_credential_service() -> CredentialService:

    return CredentialService(
        providers=get_authorization_providers()
    )