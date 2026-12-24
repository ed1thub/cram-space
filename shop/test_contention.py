"""File-backed SQLite checkout races, following circulation/test_contention.py."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase as Assertions
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.db import connections
from django.test import SimpleTestCase

from circulation.models import BookTitle

from . import services
from .models import Order, SaleItem


class CheckoutContentionTests(SimpleTestCase):
    def run_probe(self, name):
        with TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "manage.py", "shell", "-c",
                 f"from shop.test_contention import {name}; {name}()"],
                cwd=Path(__file__).resolve().parents[1],
                env={**os.environ, "CRAM_SPACE_SQLITE_PATH": str(Path(directory) / "shop.sqlite3")},
                capture_output=True, text=True, timeout=45, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_last_copy_sells_once(self):
        self.run_probe("prove_last_copy")

    def test_parallel_repeat_token_charges_once(self):
        self.run_probe("prove_replay")


def setup_probe(stock):
    call_command("migrate", verbosity=0, interactive=False)
    members = Group.objects.create(name="Member")
    a = User.objects.create_user("buyer-a")
    b = User.objects.create_user("buyer-b")
    a.groups.add(members)
    b.groups.add(members)
    title = BookTitle.objects.create(catalogue_code="SHOP-1", title="Test title", author="Fictional", subject="Study")
    item = SaleItem.objects.create(title=title, campus="M", price=Decimal("10.00"), stock=stock)
    return Assertions(), a, b, item


def buy(member, item, token):
    return services.place_order(
        member, item.pk, quantity=1, expected_total=item.price, card_last4="4242", checkout_token=token
    ).pk


def race(first, second):
    barrier = Barrier(2)

    def run(action):
        try:
            barrier.wait(10)
            return ("ok", action())
        except services.ShopError as error:
            return ("rejected", str(error))
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(run, action) for action in (first, second)]
        return [future.result(timeout=25) for future in futures]


def prove_last_copy():
    check, a, b, item = setup_probe(stock=1)
    results = race(lambda: buy(a, item, uuid4()), lambda: buy(b, item, uuid4()))
    check.assertCountEqual([result[0] for result in results], ["ok", "rejected"])
    check.assertIn(("rejected", "This book is sold out."), results)
    check.assertEqual(Order.objects.count(), 1)
    item.refresh_from_db()
    check.assertEqual(item.stock, 0)


def prove_replay():
    check, a, _, item = setup_probe(stock=3)
    token = uuid4()
    results = race(lambda: buy(a, item, token), lambda: buy(a, item, token))
    check.assertEqual(results[0], results[1])
    check.assertEqual(results[0][0], "ok")
    check.assertEqual(Order.objects.count(), 1)
    item.refresh_from_db()
    check.assertEqual(item.stock, 2)
