from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from rooms.library_policy import CAMPUS_NAMES

from circulation.models import BookCopy, BookTitle


# Fictional bibliography and inventory for the classroom demonstration.
TITLES = (
    ("DEMO-001", "Network Defence Workshop", "Avery Linden", "Cybersecurity"),
    ("DEMO-002", "Applied Database Studio", "Morgan Ellis", "Computing"),
    ("DEMO-003", "Research Skills for Study Groups", "Jordan Reed", "Study skills"),
    ("DEMO-004", "Enterprise Web Lab Notes", "Casey Quinn", "Web systems"),
)


class Command(BaseCommand):
    help = "Create a fictional two-library catalogue without modifying existing records."

    @transaction.atomic
    def handle(self, *args, **options):
        counts = [0, 0]
        for code, name, author, subject in TITLES:
            title, created = BookTitle.objects.get_or_create(
                catalogue_code=code, defaults={"title": name, "author": author, "subject": subject}
            )
            counts[0] += int(created)
            for campus, campus_name in CAMPUS_NAMES.items():
                for number in (1, 2):
                    copy_code = f"{campus}-{code}-{number}"
                    copy, created = BookCopy.objects.get_or_create(
                        code=copy_code,
                        defaults={"title": title, "campus": campus, "location": f"{campus_name} Library, shelf A"},
                    )
                    if copy.title_id != title.pk or copy.campus != campus:
                        raise CommandError(f"Inventory code {copy_code} belongs to a different holding.")
                    counts[1] += int(created)
        self.stdout.write(f"Fictional titles created: {counts[0]}")
        self.stdout.write(f"Fictional copies created: {counts[1]}")
