from publishing.models import PublicationStatus


ALLOWED_TRANSITIONS = {
    PublicationStatus.PENDING: frozenset({
        PublicationStatus.PROCESSING,
        PublicationStatus.FAILED,
    }),
    PublicationStatus.PROCESSING: frozenset({
        PublicationStatus.PENDING,
        PublicationStatus.PUBLISHED,
        PublicationStatus.FAILED,
        PublicationStatus.UNKNOWN,
    }),
    PublicationStatus.UNKNOWN: frozenset({
        PublicationStatus.PUBLISHED,
        PublicationStatus.FAILED,
    }),
    PublicationStatus.PUBLISHED: frozenset(),
    PublicationStatus.FAILED: frozenset(),
}



class InvalidPublicationTransitionError(Exception):
    pass


def validate_transition(
    current_status: PublicationStatus,
    target_status: PublicationStatus,
) -> None:

    if target_status not in ALLOWED_TRANSITIONS.get(
        current_status,
        frozenset(),
    ):
        raise InvalidPublicationTransitionError(
            f"Invalid publication transition: "
            f"{current_status} -> {target_status}"
        )