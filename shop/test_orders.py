from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction

from .models import Order, SaleItem
from .services import ShopError, collect_order, place_order, refund_order
from .test_stock import ShopTestCase

AT = datetime(2027, 1, 5, 2, tzinfo=UTC)
LATER = datetime(2027, 1, 6, 2, tzinfo=UTC)


class OrderTestCase(ShopTestCase):
    def setUp(self):
        self.item = self.put_on_sale(stock=5, price="24.95")

    def buy(self, *, member=None, item_id=None, quantity=1, expected_total=None, card_last4="4242", token=None):
        return place_order(
            member or self.member, item_id or self.item.pk, quantity=quantity,
            expected_total=Decimal("24.95") * quantity if expected_total is None else expected_total,
            card_last4=card_last4, checkout_token=token or uuid4(),
        )

    def other_member(self):
        other = User.objects.create_user("20000003")
        other.groups.add(*self.member.groups.all())
        return other

    def assert_stock(self, stock):
        self.item.refresh_from_db()
        self.assertEqual(self.item.stock, stock)

    def assert_rejected(self, message, **kwargs):
        with self.assertRaisesMessage(ShopError, message):
            self.buy(**kwargs)
        self.assertFalse(Order.objects.exists())


class PlaceOrderTests(OrderTestCase):
    def test_payment_reduces_stock_and_keeps_price(self):
        with patch("circulation.clock.now", return_value=AT):
            order = self.buy(quantity=2)
        self.assert_stock(3)
        SaleItem.objects.filter(pk=self.item.pk).update(price=Decimal("30.00"))
        self.title.title = "Renamed"
        self.title.save()
        order.refresh_from_db()
        self.assertEqual(
            (order.member, order.book_title, order.campus, order.unit_price, order.total),
            (self.member, "Database Workshop", "M", Decimal("24.95"), Decimal("49.90")),
        )
        self.assertEqual(
            (order.status, order.quantity, order.card_last4, order.paid_at, order.handled_by),
            (Order.Status.PAID, 2, "4242", AT, None),
        )
        self.assertEqual(order.number, f"CS-{order.pk:06d}")

    def test_same_token_returns_first_order(self):
        token = uuid4()
        first = self.buy(quantity=2, token=token)
        SaleItem.objects.filter(pk=self.item.pk).update(price=Decimal("30.00"), stock=0)
        self.assertEqual(self.buy(quantity=2, token=str(token)), first)
        refund_order(self.member, first.pk)
        self.assertEqual(self.buy(quantity=2, token=token).status, Order.Status.REFUNDED)
        self.assertEqual(Order.objects.count(), 1)
        self.assert_stock(2)
        other_item = self.put_on_sale(campus="S")
        for kwargs in ({"quantity": 1}, {"quantity": 2, "item_id": other_item.pk}):
            with self.assertRaisesMessage(ShopError, "already used"):
                self.buy(token=token, **kwargs)
        self.assertEqual(Order.objects.count(), 1)

    def test_token_belongs_to_one_member(self):
        token = uuid4()
        first = self.buy(token=token)
        second = self.buy(member=self.other_member(), token=token)
        self.assertNotEqual(first.pk, second.pk)

    def test_changed_total_takes_no_payment(self):
        self.assert_rejected(
            "The price changed to $24.95 each. Check the new total before paying.",
            expected_total=Decimal("20.00"),
        )
        self.assert_stock(5)

    def test_quantity_limits(self):
        SaleItem.objects.filter(pk=self.item.pk).update(stock=10)
        self.assertEqual(self.buy(quantity=5).quantity, 5)
        self.assert_stock(5)
        Order.objects.all().delete()
        for quantity in (0, 6, -1):
            self.assert_rejected("from 1 to 5", quantity=quantity)
        self.assert_stock(5)
        for stock, message in ((2, "Only 2 copies left."), (1, "Only 1 copy left."), (0, "This book is sold out.")):
            SaleItem.objects.filter(pk=self.item.pk).update(stock=stock)
            self.assert_rejected(message, quantity=3)
            self.assert_stock(stock)

    def test_bad_input_takes_no_payment(self):
        self.assert_rejected("checkout token", token="nope")
        self.assert_rejected("no longer sold", item_id=999999)
        for card_last4 in ("", "424", "42424", "424a", "４２４２", "4242\n", None):
            self.assert_rejected("last 4 digits", card_last4=card_last4)
        self.assert_stock(5)

    def test_only_members_can_buy(self):
        with self.assertRaises(PermissionDenied):
            self.buy(member=self.staff)
        self.assert_stock(5)


class CollectAndRefundTests(OrderTestCase):
    def test_member_refund_before_collection_restocks(self):
        order = self.buy(quantity=2)
        with patch("circulation.clock.now", return_value=AT):
            order = refund_order(self.member, order.pk)
        order.refresh_from_db()
        self.assertEqual(
            (order.status, order.refunded_at, order.handled_by, order.refund_reason),
            (Order.Status.REFUNDED, AT, None, ""),
        )
        self.assert_stock(5)

    def test_member_cannot_refund_collected_or_other_members_order(self):
        order = self.buy()
        with self.assertRaises(Order.DoesNotExist):
            refund_order(self.other_member(), order.pk)
        collect_order(self.staff, order.pk)
        with self.assertRaisesMessage(ShopError, "collected"):
            refund_order(self.member, order.pk)
        order.refresh_from_db()
        self.assertEqual((order.status, order.refunded_at), (Order.Status.COLLECTED, None))
        self.assert_stock(4)

    def test_staff_refund_after_collection_needs_reason_and_does_not_restock(self):
        order = self.buy()
        with patch("circulation.clock.now", return_value=AT):
            collect_order(self.staff, order.pk)
        for reason, message in (("  ", "Give a reason"), ("x" * 201, "200 characters")):
            with self.assertRaisesMessage(ShopError, message):
                refund_order(self.staff, order.pk, reason=reason)
        with patch("circulation.clock.now", return_value=LATER):
            order = refund_order(self.staff, order.pk, reason="  Pages missing  ")
        order.refresh_from_db()
        self.assertEqual(
            (order.status, order.collected_at, order.refunded_at, order.handled_by, order.refund_reason),
            (Order.Status.REFUNDED, AT, LATER, self.staff, "Pages missing"),
        )
        self.assert_stock(4)

    def test_staff_refund_before_collection_needs_reason_and_restocks(self):
        order = self.buy()
        with self.assertRaisesMessage(ShopError, "Give a reason"):
            refund_order(self.staff, order.pk)
        self.assert_stock(4)
        order = refund_order(self.staff, order.pk, reason="x" * 200)
        self.assertEqual((order.status, order.handled_by), (Order.Status.REFUNDED, self.staff))
        self.assert_stock(5)

    def test_refund_by_another_staff_member_keeps_who_collected(self):
        second_staff = User.objects.create_user("20000004")
        second_staff.groups.add(*self.staff.groups.all())
        order = self.buy()
        with patch("circulation.clock.now", return_value=AT):
            collect_order(self.staff, order.pk)
        with patch("circulation.clock.now", return_value=LATER):
            refund_order(second_staff, order.pk, reason="Pages missing")
            with self.assertRaises(ShopError):
                collect_order(second_staff, order.pk)
            refund_order(self.staff, order.pk, reason="Again")
        order.refresh_from_db()
        self.assertEqual(
            (order.status, order.collected_by, order.collected_at, order.handled_by, order.refunded_at, order.refund_reason),
            (Order.Status.REFUNDED, self.staff, AT, second_staff, LATER, "Pages missing"),
        )
        self.assert_stock(4)

    def test_repeated_collect_and_refund_change_nothing(self):
        second_staff = User.objects.create_user("20000004")
        second_staff.groups.add(*self.staff.groups.all())
        order = self.buy()
        with patch("circulation.clock.now", return_value=AT):
            collect_order(self.staff, order.pk)
        with patch("circulation.clock.now", return_value=LATER):
            again = collect_order(second_staff, order.pk)
        self.assertEqual((again.collected_at, again.handled_by), (AT, self.staff))

        other = self.buy()
        with patch("circulation.clock.now", return_value=AT):
            refund_order(self.staff, other.pk, reason="First")
        with patch("circulation.clock.now", return_value=LATER):
            refund_order(second_staff, other.pk, reason="Second")
            again = refund_order(self.member, other.pk)
        other.refresh_from_db()
        for refunded in (again, other):
            self.assertEqual(
                (refunded.refunded_at, refunded.handled_by, refunded.refund_reason), (AT, self.staff, "First")
            )
        self.assert_stock(4)

    def test_refunded_order_cannot_be_collected(self):
        order = self.buy()
        refund_order(self.member, order.pk)
        with self.assertRaisesMessage(ShopError, "refunded"):
            collect_order(self.staff, order.pk)
        order.refresh_from_db()
        self.assertEqual((order.status, order.collected_at), (Order.Status.REFUNDED, None))

    def test_only_staff_collect_and_inactive_members_cannot_refund(self):
        order = self.buy()
        with self.assertRaises(PermissionDenied):
            collect_order(self.member, order.pk)
        User.objects.filter(pk=self.member.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            refund_order(self.member, order.pk)


class OrderModelTests(OrderTestCase):
    def test_gst(self):
        order = self.buy(quantity=2)
        self.assertEqual((order.total, order.gst), (Decimal("49.90"), Decimal("4.54")))

    def test_database_rejects_impossible_orders(self):
        order = self.buy()
        for changes in (
            {"status": "lost"}, {"quantity": 0}, {"quantity": 6}, {"unit_price": Decimal("0")},
            {"campus": "X"}, {"status": "collected"}, {"status": "refunded"},
            {"collected_at": AT}, {"refunded_at": AT},
            {"status": "collected", "collected_at": AT, "refunded_at": AT},
        ):
            with self.subTest(changes), self.assertRaises(IntegrityError), transaction.atomic():
                Order.objects.filter(pk=order.pk).update(**changes)
        other = self.buy()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Order.objects.filter(pk=other.pk).update(checkout_token=order.checkout_token)
