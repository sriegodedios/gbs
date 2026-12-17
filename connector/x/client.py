import requests
import base64
from django.core.cache import cache


class XConnector:
    BASE_URL = "https://api.x.com/2"

    def __init__(
        self,
        access_token,
        *,
        cache_namespace="app",
    ):
        self.cache_namespace = cache_namespace

        self.headers = {
            "Authorization": f"Bearer {access_token}"
        }

    def search_users(self, query, max_results=10):
        response = requests.get(
            f"{self.BASE_URL}/users/search",
            headers=self.headers,
            params={
                "query": query,
                "max_results": max_results,
                "user.fields": "profile_image_url,verified"
            },
            timeout=10
        )

        response.raise_for_status()

        return response.json().get("data", [])
    def get_user(self, username):
        username = username.strip().lstrip("@").lower()

        key = f"x:{self.cache_namespace}:user:{username}"

        user = cache.get(key)

        if user is not None:
            return user

        response = requests.get(
            f"{self.BASE_URL}/users/by/username/{username}",
            headers=self.headers,
            params={
                "user.fields": "profile_image_url,verified"
            },
            timeout=10
        )

        response.raise_for_status()

        user = response.json().get("data")

        if user is not None:
            cache.set(key, user, timeout=3600)

        return user

import requests


class XClient:

    def get_me(self, *, access_token: str) -> dict:
        response = requests.get(
            "https://api.x.com/2/users/me",
            headers={
                "Authorization": f"Bearer {access_token}",
            },
            params={"user.fields": "profile_image_url"},
            timeout=15,
        )

        response.raise_for_status()

        return response.json()["data"]

    def create_post(
        self,
        *,
        access_token: str,
        text: str,
        media_ids: tuple[str, ...] = (),
    ) -> dict:

        if not text.strip() and not media_ids:
            raise ValueError(
                "A post requires text or media."
            )

        if len(media_ids) > 4:
            raise ValueError(
                "A post cannot contain more than four photos."
            )

        if any(
            not isinstance(media_id, str)
            or not media_id.isascii()
            or not media_id.isdigit()
            for media_id in media_ids
        ):
            raise ValueError("Invalid media ID.")

        payload = {}

        if text.strip():
            payload["text"] = text

        if media_ids:
            payload["media"] = {
                "media_ids": list(media_ids),
            }

        response = requests.post(
            "https://api.x.com/2/tweets",
            headers={
                "Authorization": f"Bearer {access_token}",
            },
            json=payload,
            timeout=15,
            allow_redirects=False,
        )

        response.raise_for_status()

        if response.status_code != 201:
            raise XUnexpectedResponseError(
                f"Unexpected HTTP status: "
                f"{response.status_code}"
            )

        return response.json()


    def upload_image(
        self,
        *,
        access_token: str,
        content: bytes,
        mime_type: str,
    ) -> str:

        supported_types = {
            "image/jpeg",
            "image/png",
            "image/webp",
        }

        if mime_type not in supported_types:
            raise ValueError("Unsupported image format.")

        if not content or len(content) > 5_000_000:
            raise ValueError("Invalid image size.")

        response = requests.post(
            "https://api.x.com/2/media/upload",
            headers={
                "Authorization": f"Bearer {access_token}",
            },
            json={
                "media": base64.b64encode(
                    content
                ).decode("ascii"),
                "media_category": "tweet_image",
            },
            timeout=(5, 30),
            allow_redirects=False,
        )

        response.raise_for_status()

        if response.status_code != 200:
            raise XUnexpectedResponseError(
                "Unexpected media upload response."
            )

        payload = response.json()

        data = (
            payload.get("data")
            if isinstance(payload, dict)
            else None
        )

        media_id = (
            data.get("id")
            if isinstance(data, dict)
            else None
        )

        if (
            not isinstance(media_id, str)
            or not media_id.isascii()
            or not media_id.isdigit()
        ):
            raise XUnexpectedResponseError(
                "Media upload did not return a valid ID."
            )

        processing = data.get("processing_info")

        if processing and (
            not isinstance(processing, dict)
            or processing.get("state") != "succeeded"
        ):
            raise XUnexpectedResponseError(
                "Media processing is not complete."
            )

        return media_id


    
class XUnexpectedResponseError(Exception):
    pass