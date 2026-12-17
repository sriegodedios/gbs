from dataclasses import dataclass, field


@dataclass(frozen=True, kw_only=True)
class MediaPayload:
    content: bytes = field(repr=False)
    mime_type: str

class MediaReadError(Exception):
    pass


class MediaContentUnavailableError(MediaReadError):
    pass


class MediaTooLargeError(MediaReadError):
    pass


class MediaIntegrityError(MediaReadError):
    pass


class MediaStorageUnavailableError(MediaReadError):
    pass