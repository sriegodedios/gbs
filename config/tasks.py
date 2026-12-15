from uuid import UUID

from celery import shared_task
from django.conf import settings

from config.composition import run_publication
from publishing.services.batch import process_publication_batch

@shared_task(name="publishing.execute_publication")
def execute_publication_task(
    publication_id: str,
) -> bool:

    if not getattr(
        settings,
        "PUBLICATION_EXECUTION_ENABLED",
        False,
    ):
        raise RuntimeError(
            "Publication execution is disabled."
        )

    return run_publication(
        publication_id=UUID(publication_id),
    )

@shared_task(name="publishing.process_batch")
def process_publication_batch_task(
    batch_size: int = 10,
    time_budget_seconds: float = 30.0,
) -> int:

    if not getattr(
        settings,
        "PUBLICATION_EXECUTION_ENABLED",
        False,
    ):
        return 0

    return process_publication_batch(
        runner=run_publication,
        batch_size=batch_size,
        time_budget_seconds=time_budget_seconds,
    )
