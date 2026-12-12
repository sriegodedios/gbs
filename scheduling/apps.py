from django.apps import AppConfig


class SchedulingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "scheduling"

    def ready(self):
        from core.events import event_bus
        from core.contracts.events import (
            PostSubmitted,
            PublicationAccepted,
        )
        from .handlers import (
            handle_post_submitted,
            handle_publication_accepted,
        )

        event_bus.subscribe(
            PostSubmitted,
            handle_post_submitted,
        )
        # Register the PublicationAccepted handler
        event_bus.subscribe(
            PublicationAccepted,
            handle_publication_accepted,
        )
