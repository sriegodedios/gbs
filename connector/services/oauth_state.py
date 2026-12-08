import json
import secrets
import re

from django_redis import get_redis_connection


class InvalidOAuthState(Exception):
    pass


class OAuthStateService:

    TTL = 600
    PREFIX = "gbs:oauth:state"

    def __init__(self, redis=None):
        self.redis = (
            redis if redis is not None
            else get_redis_connection("default")
        )

    def _key(self, provider: str, state: str) -> str:
        return f"{self.PREFIX}:{provider}:{state}"

    def create(
        self,
        *,
        provider: str,
        user_id: str,
        session_key: str,
        code_verifier: str,
    ) -> str:

        if not session_key:
            raise InvalidOAuthState("Session required.")

        state = secrets.token_urlsafe(32)

        payload = {
            "provider": provider,
            "user_id": str(user_id),
            "session_key": session_key,
            "code_verifier": code_verifier,
        }

        created = self.redis.set(
            self._key(provider, state),
            json.dumps(payload),
            ex=self.TTL,
            nx=True,
        )

        if not created:
            raise InvalidOAuthState(
                "Unable to create OAuth state."
            )

        return state

    def consume(
        self,
        *,
        provider: str,
        state: str,
        user_id: str,
        session_key: str,
    ) -> dict:

        if not state or not re.fullmatch(
            r"[A-Za-z0-9_-]{43}", state
        ):
            raise InvalidOAuthState("Invalid OAuth state.")

        if not session_key:
            raise InvalidOAuthState("Session required.")

        payload = self.redis.getdel(
            self._key(provider, state)
        )

        if payload is None:
            raise InvalidOAuthState(
                "OAuth state is invalid or expired."
            )

        data = json.loads(payload)

        if (
            data["provider"] != provider
            or data["user_id"] != str(user_id)
            or data["session_key"] != session_key
        ):
            raise InvalidOAuthState(
                "OAuth state does not match the session."
            )

        return data