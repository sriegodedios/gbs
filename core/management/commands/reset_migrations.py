from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Reset migration files for local Django applications."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Confirm migration deletion.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Migration reset is only available in development."
            )

        if not options["force"]:
            raise CommandError(
                "Use --force to confirm migration deletion."
            )

        base_dir = Path(settings.BASE_DIR).resolve()
        deleted = 0

        for app in apps.get_app_configs():
            app_path = Path(app.path).resolve()

            if not app_path.is_relative_to(base_dir):
                continue

            if any(
                part in ("site-packages", "dist-packages")
                for part in app_path.parts
            ):
                continue

            migrations_dir = app_path / "migrations"

            if not migrations_dir.is_dir():
                continue

            if not migrations_dir.resolve().is_relative_to(base_dir):
                continue

            for file in migrations_dir.glob("*.py"):
                if file.name == "__init__.py":
                    continue

                file.unlink()
                deleted += 1

                self.stdout.write(
                    self.style.WARNING(
                        f"Deleted: {app.label}/{file.name}"
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully deleted {deleted} migration files."
            )
        )