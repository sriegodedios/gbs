from connector.x.tokens import normalize_tokens

import base64
import hashlib
import secrets
import requests

from urllib.parse import urlencode
from django.conf import settings


class XOAuth:
    AUTHORIZE_URL = "https://x.com/i/oauth2/authorize"
    TOKEN_URL = "https://api.x.com/2/oauth2/token"

    SCOPES = [
        "tweet.read",
        "tweet.write",
        "users.read",
        "media.write",
        "offline.access",
    ]

    @staticmethod
    def generate_state():
        return secrets.token_urlsafe(32)

    @staticmethod
    def generate_verifier():
        return secrets.token_urlsafe(64)

    @staticmethod
    def generate_challenge(verifier):
        digest = hashlib.sha256(verifier.encode()).digest()

        return base64.urlsafe_b64encode(
            digest
        ).decode().rstrip("=")

    def authorize(self, state, verifier):
        params = {
            "response_type": "code",
            "client_id": settings.X_CLIENT_ID,
            "redirect_uri": settings.X_REDIRECT_URI,
            "scope": " ".join(self.SCOPES),
            "state": state,
            "code_challenge": self.generate_challenge(verifier),
            "code_challenge_method": "S256",
        }

        return f"{self.AUTHORIZE_URL}?{urlencode(params)}"

    def exchange(self, code, verifier):
        return self._token({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings.X_REDIRECT_URI,
            "code_verifier": verifier,
        })

    def refresh(self, refresh_token):
        return self._token({
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        })

    def _token(self, data):
        response = requests.post(
            self.TOKEN_URL,
            auth=(
                settings.X_CLIENT_ID,
                settings.X_CLIENT_SECRET,
            ),
            data=data,
            timeout=15,
        )

        response.raise_for_status()

        return normalize_tokens(response.json())

    def me(self, access_token):
        response = requests.get(
            "https://api.x.com/2/users/me",
            headers={
                "Authorization": f"Bearer {access_token}"
            },
            timeout=15
        )

        response.raise_for_status()

        return response.json()["data"]
