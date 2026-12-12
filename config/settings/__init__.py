"""Compose Django settings; base loads the project .env before other modules."""

from .base import *  # noqa: F403
from .infrastructure import *  # noqa: F403
from .workers import *  # noqa: F403
from .integrations import *  # noqa: F403
from .media import *  # noqa: F403
from .publication import * # noqa: F403