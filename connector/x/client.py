import requests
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
    ) -> dict:
        response = requests.post(
            "https://api.x.com/2/tweets",
            headers={
                "Authorization": f"Bearer {access_token}",
            },
            json={
                "text": text,
            },
            timeout=15,
            allow_redirects=False,
        )

        response.raise_for_status()

        if response.status_code != 201:
            raise XUnexpectedResponseError(
                f"Unexpected HTTP status: {response.status_code}"
            )

        return response.json()

    
class XUnexpectedResponseError(Exception):
    pass