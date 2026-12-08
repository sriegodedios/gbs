from connector.x.tokens import normalize_tokens

from connector.services.connections import ConnectionService

from connector.services.authorization import AuthorizationService
from connector.services.oauth_state import OAuthStateService
from connector.x.authorization import XAuthorizationProvider
from connector.x.client import XClient


def get_x_authorization_service() -> AuthorizationService:
    return AuthorizationService(
        provider=XAuthorizationProvider(),
        provider_name="x",
        state_service=OAuthStateService(),
    )


def connect_x_account(*, tokens: dict, connected_by):
    tokens = normalize_tokens(tokens)
    client = XClient()

    user = client.get_me(
        access_token=tokens["access_token"],
    )

    return ConnectionService().connect(
        provider="x",
        external_id=user["id"],
        username=user["username"],
        name=user["name"],
        profile_image_url=user.get("profile_image_url") or "",
        tokens=tokens,
        scopes=tokens.get("scopes", []),
        connected_by=connected_by,
    )
