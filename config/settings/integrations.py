"""OAuth and external service configuration."""

import os

X_BEARER_TOKEN = os.getenv('X_BEARER_TOKEN', ''),

SALT_KEY = os.environ["SALT_KEY"]

GBS_CONNECTIONS_URL = os.environ["GBS_CONNECTIONS_URL"]

X_CLIENT_ID = os.environ["X_CLIENT_ID"]
X_CLIENT_SECRET = os.environ["X_CLIENT_SECRET"]
X_REDIRECT_URI = os.environ["X_REDIRECT_URI"]

X_SCOPES = [
    "tweet.read",
    "tweet.write",
    "users.read",
    "offline.access",
]
