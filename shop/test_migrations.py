from datetime import datetime, timezone
from uuid import uuid4

from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

AT = datetime(2027, 1, 5, 2, tzinfo=timezone.utc)


class CollectedByMigrationTests(TransactionTestCase):
    def setUp(self):
        leaves = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, leaves)
        self.migrate([("shop", "0003_order_collected_not_refunded")])

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return MigrationExecutor(connection).loader.project_state(targets).apps

    def test_known_collectors_are_kept_and_lost_ones_stay_unknown(self):
        apps = MigrationExecutor(connection).loader.project_state([("shop", "0003_order_collected_not_refunded")]).apps
        member, staff = User.objects.create(username="20000001"), User.objects.create(username="20000002")
        title = apps.get_model("circulation", "BookTitle").objects.create(
            title="Legacy", author="A", subject="S", catalogue_code="LEG-1")
        item = apps.get_model("shop", "SaleItem").objects.create(title=title, campus="M", price=10, stock=5)

        def order(**fields):
            return apps.get_model("shop", "Order").objects.create(
                member_id=member.pk, item=item, book_title="Legacy", campus="M", unit_price=10, quantity=1,
                card_last4="4242", checkout_token=uuid4(), paid_at=AT, **fields).pk

        paid = order(status="paid")
        collected = order(status="collected", collected_at=AT, handled_by_id=staff.pk)
        refunded_later = order(status="refunded", collected_at=AT, refunded_at=AT, handled_by_id=staff.pk)
        by_member = order(status="refunded", refunded_at=AT)

        new = self.migrate([("shop", "0004_order_collected_by")])

        rows = {row.pk: (row.status, row.collected_by_id, row.handled_by_id)
                for row in new.get_model("shop", "Order").objects.all()}
        self.assertEqual(rows, {
            paid: ("paid", None, None),
            collected: ("collected", staff.pk, staff.pk),
            refunded_later: ("refunded", None, staff.pk),
            by_member: ("refunded", None, None),
        })
        self.assertEqual(new.get_model("shop", "SaleItem").objects.get().stock, 5)
