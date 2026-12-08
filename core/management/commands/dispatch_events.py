from django.core.management.base import BaseCommand

from core.outbox.dispatcher import dispatch_next_event


class Command(BaseCommand):

    help = "Dispatch pending outbox events."

    def handle(self, *args, **options):

        count = 0

        while dispatch_next_event():
            count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Dispatched {count} events."
            )
        )