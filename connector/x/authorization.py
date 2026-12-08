from connector.x.tokens import normalize_tokens

import requests

from urllib.parse import urlencode
from django.conf import settings

from connector.interfaces.authorization import (
    IAuthorizationProvider,
)


class XAuthorizationProvider(IAuthorizationProvider):

    AUTHORIZATION_URL = "https://x.com/i/oauth2/authorize"
    TOKEN_URL = "https://api.x.com/2/oauth2/token"

    SCOPES = [
        "tweet.read",
        "tweet.write",
        "users.read",
        "media.write",
        "offline.access",
    ]

    def get_authorization_url(
        self,
        *,
        state: str,
        code_challenge: str,
    ) -> str:

        params = {
            "response_type": "code",
            "client_id": settings.X_CLIENT_ID,
            "redirect_uri": settings.X_REDIRECT_URI,
            "scope": " ".join(self.SCOPES),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }

        return f"{self.AUTHORIZATION_URL}?{urlencode(params)}"

    def exchange_code(
        self,
        *,
        code: str,
        code_verifier: str,
    ) -> dict:

        return self._request_token({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings.X_REDIRECT_URI,
            "code_verifier": code_verifier,
        })

    def refresh_token(
        self,
        *,
        refresh_token: str,
    ) -> dict:

        return self._request_token({
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        })

    def _request_token(self, data: dict) -> dict:

        response = requests.post(
            self.TOKEN_URL,
            data=data,
            auth=(
                settings.X_CLIENT_ID,
                settings.X_CLIENT_SECRET,
            ),
            timeout=15,
        )

        response.raise_for_status()

        return normalize_tokens(response.json())
