from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .models import Order
from .services import collect_order, refund_order
from .test_orders import AT, OrderTestCase


class OrderPageTestCase(OrderTestCase):
    def setUp(self):
        super().setUp()
        User.objects.filter(pk=self.member.pk).update(
            first_name="Ana", last_name="Reid", email="ana@example.test")
        self.member.refresh_from_db()

    def order(self, *, at=AT, **kwargs):
        with patch("circulation.clock.now", return_value=at):
            return self.buy(**kwargs)

    def numbers(self, response):
        return [order.number for order in response.context["page"]]


class MyOrdersTests(OrderPageTestCase):
    url = "/shop/orders/"

    def setUp(self):
        super().setUp()
        self.client.force_login(self.member)

    def refund(self, order, **kwargs):
        return self.client.post(reverse("shop:refund", args=[order.pk]), **kwargs)

    def test_member_sees_only_own_orders(self):
        self.assertEqual(reverse("shop:my-orders"), self.url)
        empty = self.client.get(self.url)
        self.assertContains(empty, f'href="{reverse("shop:list")}"', count=2)

        older = self.order(quantity=2)
        newer = self.order(at=AT + timedelta(days=1))
        theirs = self.order(member=self.other_member())
        page = self.client.get(self.url)
        self.assertEqual(self.numbers(page), [newer.number, older.number])
        self.assertNotContains(page, theirs.number)
        for text in ("Database Workshop", "Melbourne", "2 copies", "$49.90", "Paid", "5 January 2027",
                     "Pick up at the Melbourne library. Bring photo ID.",
                     f'href="{reverse("shop:receipt", args=[older.pk])}"',
                     f'aria-label="Refund order {older.number}"'):
            self.assertContains(page, text)
        self.assertContains(page, f'href="{self.url}" aria-current="page"')
        self.assertIn("no-store", page.headers["Cache-Control"])

    def test_twenty_per_page_without_a_query_per_order(self):
        self.order()
        with CaptureQueriesContext(connection) as few:
            self.client.get(self.url)
        self.item.stock = 30
        self.item.save()
        for _ in range(20):
            self.order()
        with self.assertNumQueries(len(few)):
            page = self.client.get(self.url)
        self.assertEqual(len(page.context["page"]), 20)

    def test_member_can_refund_paid_order_only(self):
        order = self.order()
        for _ in range(2):
            response = self.refund(order, follow=True)
            self.assertRedirects(response, self.url)
            self.assertContains(response, "The demo payment was refunded.")
        self.assert_stock(5)
        self.assertContains(response, "Refunded")
        self.assertNotContains(response, "Pick up at")
        self.assertNotContains(response, 'aria-label="Refund order')

        collected = self.order()
        collect_order(self.staff, collected.pk)
        response = self.refund(collected)
        self.assertContains(response, "This order was already collected.", status_code=409)
        self.assertRegex(response.content.decode(), r'href="/bookings/[^>]*aria-current="page"')
        collected.refresh_from_db()
        self.assertEqual(collected.status, Order.Status.COLLECTED)
        self.assert_stock(4)
        self.assertNotContains(self.client.get(self.url), "Pick up at")

    def test_another_members_or_unknown_order_is_the_styled_404(self):
        theirs = self.order(member=self.other_member())
        for pk in (theirs.pk, theirs.pk + 100, 10**30):
            response = self.client.post(reverse("shop:refund", args=[pk]))
            self.assertContains(response, "Page unavailable", status_code=404)
        theirs.refresh_from_db()
        self.assertEqual(theirs.status, Order.Status.PAID)

    def test_receipt_links_to_my_orders_and_stops_asking_for_pickup(self):
        order = self.order()
        receipt = reverse("shop:receipt", args=[order.pk])
        page = self.client.get(receipt)
        self.assertContains(page, f'href="{self.url}"')
        self.assertContains(page, "Pick up at the Melbourne library.")
        collect_order(self.staff, order.pk)
        self.assertNotContains(self.client.get(receipt), "Pick up at")
        refund_order(self.staff, order.pk, reason="Faulty")
        self.assertNotContains(self.client.get(receipt), "Pick up at")

    def test_refund_is_for_logged_in_members_by_post(self):
        order = self.order()
        url = reverse("shop:refund", args=[order.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}",
                             fetch_redirect_response=False)
        self.assertEqual(self.client.post(url).status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)


class StaffOrderPageTests(OrderPageTestCase):
    url = "/shop/staff/"

    def setUp(self):
        super().setUp()
        self.client.force_login(self.staff)

    def found(self, **query):
        return self.numbers(self.client.get(self.url, query))

    def act(self, name, order, query="", **data):
        return self.client.post(reverse(f"shop:staff-{name}", args=[order.pk]) + query, data)

    def test_queue_lists_paid_orders_oldest_first_with_their_details(self):
        newer = self.order(at=AT + timedelta(days=1))
        older = self.order(quantity=2)
        done = self.order()
        collect_order(self.staff, done.pk)
        page = self.client.get(self.url)
        self.assertEqual(self.numbers(page), [older.number, newer.number])
        for text in ("Orders to collect", "Ana Reid (20000001)", "Database Workshop", "Melbourne", "2 copies",
                     "$49.90", "Card ending 4242", "Paid 5 January 2027",
                     'data-confirm="Check photo ID for Ana Reid (20000001) before handing over the book."',
                     f'aria-label="Collect order {older.number}"', f'aria-label="Refund order {older.number}"',
                     f'<label for="reason-{older.pk}">'):
            self.assertContains(page, text)
        self.assertIn("no-store", page.headers["Cache-Control"])

    def test_empty_search_points_to_the_other_status_tabs(self):
        self.assertContains(self.client.get(self.url, {"q": "nobody"}),
                            "No orders match your filters. Try the other status tabs.")
        self.assertNotContains(self.client.get(self.url), "Try the other status tabs.")

    def test_names_are_escaped_in_the_dialog_text(self):
        User.objects.filter(pk=self.member.pk).update(first_name='"><script>')
        self.order()
        self.assertNotContains(self.client.get(self.url), '"><script>')

    def test_staff_finds_order_by_number_name_and_member_number(self):
        order = self.order()
        other = self.order(member=self.other_member())
        for query in (order.number, f"cs-{order.pk}", str(order.pk), "Ana Reid", "20000001", "ana@example",
                      "Ana Reid (20000001)"):
            with self.subTest(query=query):
                self.assertIn(order.number, self.found(q=query))
        self.assertEqual(self.found(q=order.number), [order.number])
        self.assertEqual(self.found(q="20000001"), [order.number])
        self.assertEqual(self.found(q="20000003"), [other.number])
        for query in ("nobody", "9" * 30, "CS-" + "9" * 30):
            with self.subTest(query=query):
                self.assertEqual(self.found(q=query), [])

    def test_library_and_status_filters_and_who_handled(self):
        paid = self.order()
        sydney = self.order(item_id=self.put_on_sale(campus="S", price="24.95").pk)
        collected = self.order()
        collect_order(self.staff, collected.pk)
        by_staff = self.order()
        refund_order(self.staff, by_staff.pk, reason="Pages missing")
        by_member = self.order()
        refund_order(self.member, by_member.pk)
        User.objects.filter(pk=self.staff.pk).update(first_name="Sam")

        self.assertEqual(self.found(campus="S"), [sydney.number])
        self.assertEqual(self.found(campus="bad", status="bad"), [paid.number, sydney.number])
        page = self.client.get(self.url, {"status": "collected"})
        self.assertEqual(self.numbers(page), [collected.number])
        self.assertContains(page, "Collected by Sam (20000002)")
        self.assertContains(page, f'aria-label="Refund order {collected.number}"')
        self.assertNotContains(page, 'aria-label="Collect order')
        page = self.client.get(self.url, {"status": "refunded"})
        self.assertEqual(self.numbers(page), [by_staff.number, by_member.number])
        for text in ("Refunded by Sam (20000002)", "Refunded by the member", "Pages missing"):
            self.assertContains(page, text)
        self.assertNotContains(page, 'aria-label="Refund order')

        self.client.force_login(self.member)
        self.assertNotContains(self.client.get(reverse("shop:my-orders")), "20000002")

    def test_refunded_order_shows_who_collected_it(self):
        second_staff = User.objects.create_user("20000009", first_name="Lee")
        second_staff.groups.add(*self.staff.groups.all())
        order = self.order()
        collect_order(self.staff, order.pk)
        refund_order(second_staff, order.pk, reason="Pages missing")
        page = self.client.get(self.url, {"status": "refunded"})
        self.assertContains(page, "Collected by 20000002")
        self.assertContains(page, "Refunded by Lee (20000009)")
        # Orders refunded before the collector was recorded.
        Order.objects.filter(pk=order.pk).update(collected_by=None)
        self.assertContains(self.client.get(self.url, {"status": "refunded"}), "Collected, staff member not recorded")

    def test_staff_queue_marks_orders_older_than_14_days(self):
        old = self.order(at=AT - timedelta(days=14, seconds=1))
        edge = self.order(at=AT - timedelta(days=14))
        with patch("circulation.clock.now", return_value=AT):
            page = self.client.get(self.url)
        self.assertContains(page, "Not collected", count=1)
        self.assertLess(page.content.decode().index("Not collected"), page.content.decode().index(edge.number))
        old.refresh_from_db()
        self.assertEqual(old.status, Order.Status.PAID)
        self.assert_stock(3)

    def test_25_per_page_without_a_query_per_order(self):
        handled = self.order()
        collect_order(self.staff, handled.pk)
        with CaptureQueriesContext(connection) as few:
            self.client.get(self.url, {"status": "collected"})
        self.item.stock = 40
        self.item.save()
        for number in range(26):
            member = User.objects.create_user(str(30000000 + number))
            member.groups.add(*self.member.groups.all())
            collect_order(self.staff, self.order(member=member).pk)
        with self.assertNumQueries(len(few)):
            page = self.client.get(self.url, {"status": "collected"})
        self.assertEqual(len(page.context["page"]), 25)
        self.assertEqual(len(self.found(status="collected", page="2")), 2)

    def test_collect_keeps_tab_and_filters_and_can_repeat(self):
        order = self.order()
        for _ in range(2):
            response = self.act("collect", order, "?tab=orders&q=Ana&campus=M")
            self.assertRedirects(response, f"{self.url}?tab=orders&q=Ana&campus=M",
                                 fetch_redirect_response=False)
        self.assertContains(self.client.get(self.url), f"{order.number} marked as collected.")
        order.refresh_from_db()
        self.assertEqual((order.status, order.handled_by), (Order.Status.COLLECTED, self.staff))

    def test_staff_refund_needs_a_reason_and_never_restocks_a_collected_order(self):
        order = self.order()
        collect_order(self.staff, order.pk)
        for reason, message in (("  ", "Give a reason for the refund."), ("x" * 201, "200 characters")):
            self.assertContains(self.act("refund", order, reason=reason), message, status_code=409)
        for reason in ("Faulty copy", "Again"):
            self.assertRedirects(self.act("refund", order, "?status=collected", reason=reason),
                                 f"{self.url}?status=collected&tab=orders", fetch_redirect_response=False)
        order.refresh_from_db()
        self.assertEqual((order.status, order.refund_reason), (Order.Status.REFUNDED, "Faulty copy"))
        self.assert_stock(4)
        self.assertContains(self.act("collect", order), "was refunded and cannot be collected", status_code=409)

        paid = self.order()
        self.act("refund", paid, reason="Damaged")
        self.assert_stock(4)

    def test_collect_and_refund_need_post_and_staff_role(self):
        order = self.order()
        urls = [reverse(f"shop:staff-{name}", args=[order.pk]) for name in ("collect", "refund")]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(reverse("shop:staff-collect", args=[order.pk + 100])).status_code, 404)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        for url in urls:
            self.assertEqual(self.client.post(url, {"reason": "x"}).status_code, 403)
        self.client.logout()
        for url in urls:
            self.assertRedirects(self.client.post(url), f"{reverse('login')}?next={url}",
                                 fetch_redirect_response=False)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_stock_tab_names_each_save_button_and_shows_errors_once(self):
        response = self.client.post(
            reverse("shop:staff-item", args=[self.item.pk]) + "?tab=stock",
            {"price": "24.95", "stock_change": "-9", "token": "00000000-0000-4000-8000-000000000001"})
        self.assertContains(response, "Stock cannot go below zero.", count=1, status_code=409)
        self.assertContains(response, "Database Workshop (Melbourne) was not saved.", status_code=409)
        self.assertContains(response, 'aria-label="Save Database Workshop (Melbourne)">Save</button>',
                            status_code=409)
        hidden = self.client.post(
            reverse("shop:staff-item", args=[self.item.pk]) + "?tab=stock&q=nothing",
            {"price": "24.95", "stock_change": "-9", "token": "00000000-0000-4000-8000-000000000002"})
        self.assertContains(hidden, "Stock cannot go below zero.", count=1, status_code=409)
