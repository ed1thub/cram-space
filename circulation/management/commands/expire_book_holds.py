from django.core.management.base import BaseCommand

from circulation.services import expire_due_holds


class Command(BaseCommand):
    help = "Close expired uncollected holds and release copies in custody."

    def handle(self, *args, **options):
        self.stdout.write(f"Expired holds: {expire_due_holds()}")
