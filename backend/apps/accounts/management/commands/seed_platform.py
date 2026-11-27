from django.core.management.base import BaseCommand

from scripts.seed_data import run_seed


class Command(BaseCommand):
    help = "Seed initial Official Statistical System data, users, competencies, courses, and assessments."

    def handle(self, *args, **options):
        run_seed()
        self.stdout.write(self.style.SUCCESS("Successfully seeded OSS Learning & Competency Platform data."))
