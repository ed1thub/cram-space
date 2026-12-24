from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from circulation.models import BookTitle
from rooms.library_policy import CAMPUS_NAMES
from shop.models import SaleItem

# Fictional prices and stock for the classroom demonstration.
STOCK = (
    ("DEMO-001", Decimal("34.95"), 6),
    ("DEMO-002", Decimal("42.00"), 4),
    ("DEMO-003", Decimal("19.50"), 10),
    ("DEMO-004", Decimal("27.00"), 3),
)


class Command(BaseCommand):
    help = "Put the demonstration titles on sale at both libraries without modifying existing records."

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        for code, price, stock in STOCK:
            title = BookTitle.objects.filter(catalogue_code=code).first()
            if title is None:
                raise CommandError(f"Title {code} is missing. Run seed_books first.")
            for campus in CAMPUS_NAMES:
                _, created = SaleItem.objects.get_or_create(
                    title=title, campus=campus, defaults={"price": price, "stock": stock}
                )
                created_count += int(created)
        self.stdout.write(f"Sale items created: {created_count}")
