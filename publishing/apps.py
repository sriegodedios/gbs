from django.apps import AppConfig


class PublishingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "publishing"

    def ready(self):
        from core.events import event_bus
        from core.contracts.events import PublicationRequested
        from .handlers import handle_publication_requested

        event_bus.subscribe(
            PublicationRequested,
            handle_publication_requested,
        )