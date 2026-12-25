from datetime import UTC, datetime
from decimal import Decimal
from html import escape
from unittest.mock import patch
from urllib.parse import quote
from uuid import uuid4

from django.contrib.auth.models import User
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from circulation.models import BookCopy, BookTitle

from .forms import CardForm
from .models import Order, SaleItem
from .test_stock import ShopTestCase

NOW = datetime(2026, 12, 24, 2, tzinfo=UTC)
TOKEN = "00000000-0000-4000-8000-000000000000"
NUMBER = "1234 5678 9012 3456"
CARD = {"card_number": NUMBER, "card_name": "Zed Testcard", "expiry": "12 / 30", "cvc": "987"}


def card_errors(**change):
    with patch("circulation.clock.now", return_value=NOW):
        return set(CardForm({**CARD, **change}).errors)


class CardFormTests(ShopTestCase):
    def test_any_16_digits_are_accepted(self):
        for number in (NUMBER, "1234567890123456", "1234-5678-9012-3456"):
            with self.subTest(number=number):
                form = CardForm({**CARD, "card_number": number})
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.last4, "3456")
        for number in ("123456789012345", "12345678901234567", "1234 5678 9012 345a", "１２３４５６７８９０１２３４５６", ""):
            with self.subTest(number=number):
                self.assertEqual(card_errors(card_number=number), {"card_number"})

    def test_expiry(self):
        for expiry in ("12/26", "12 / 26", "01/27"):
            with self.subTest(expiry=expiry):
                self.assertEqual(card_errors(expiry=expiry), set())
        for expiry in ("11/26", "13/27", "00/27", "1/27", "abc"):
            with self.subTest(expiry=expiry):
                self.assertEqual(card_errors(expiry=expiry), {"expiry"})

    def test_expiry_uses_the_local_date(self):
        # 31 December 14:00 UTC is already January in Melbourne.
        with patch("circulation.clock.now", return_value=datetime(2026, 12, 31, 14, tzinfo=UTC)):
            self.assertIn("expiry", CardForm({**CARD, "expiry": "12/26"}).errors)

    def test_cvc_needs_three_digits(self):
        self.assertEqual(card_errors(cvc="012"), set())
        for cvc in ("12", "1234", "12a"):
            with self.subTest(cvc=cvc):
                self.assertEqual(card_errors(cvc=cvc), {"cvc"})

    def test_name_is_required_and_short(self):
        for name in ("", "x" * 101):
            self.assertEqual(card_errors(card_name=name), {"card_name"})


class PageTestCase(ShopTestCase):
    def setUp(self):
        self.item = self.put_on_sale(stock=5, price="24.95")
        self.url = reverse("shop:checkout", args=[self.item.pk])
        patcher = patch("circulation.clock.now", return_value=NOW)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client.force_login(self.member)

    def pay(self, **change):
        return self.client.post(self.url, {
            "quantity": "2", "checkout_token": TOKEN, "expected_total": "49.90", **CARD, **change,
        })

    def assert_no_card_secrets(self, response):
        for secret in (NUMBER, "1234567890123456", 'value="987"'):
            self.assertNotContains(response, secret, status_code=response.status_code)


class CheckoutTests(PageTestCase):
    def test_form_shows_total_demo_notice_and_protected_inputs(self):
        response = self.client.get(self.url, {"quantity": "2"})
        self.assertContains(response, "Pay $49.90")
        self.assertContains(response, "Demo checkout. Do not enter a real card. Any 16 digits, a future expiry "
                                      "date and any 3-digit CVC will work. No money is taken.")
        self.assertContains(response, 'name="expected_total" value="49.90"')
        self.assertContains(response, 'autocomplete="off"', count=5)
        self.assertIn("no-store", response["Cache-Control"])

    def test_bad_quantity_in_url_falls_back(self):
        SaleItem.objects.filter(pk=self.item.pk).update(stock=3)
        for quantity in ("0", "4", "99", "-1", "abc", ""):
            with self.subTest(quantity=quantity):
                response = self.client.get(self.url, {"quantity": quantity})
                self.assertContains(response, "Pay $24.95")
                self.assertNotContains(response, '<option value="4"')

    def test_unknown_item_is_the_styled_404(self):
        response = self.client.get(reverse("shop:checkout", args=[9999]))
        self.assertContains(response, "Page unavailable", status_code=404)

    def test_only_members_can_check_out(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.pay().status_code, 403)
        self.assertFalse(Order.objects.exists())

    def test_failed_payment_page_does_not_repeat_card_number_or_cvc(self):
        response = self.pay(card_name="")
        self.assertContains(response, 'value="12 / 30"', status_code=400)
        self.assertContains(response, '<p role="alert" tabindex="-1" autofocus class="status-warning">'
                                      'No payment was taken. Check the card details below.</p>', status_code=400, html=True)
        self.assert_no_card_secrets(response)
        response = self.pay(expected_total="1.00")
        self.assertContains(response, 'value="Zed Testcard"', status_code=409)
        self.assert_no_card_secrets(response)
        self.assertFalse(Order.objects.exists())

    def test_card_error_says_why_the_total_changed(self):
        price = "The price changed to $30.00 each. Check the new total before paying."
        stock = "Only 1 copy left. Check the new total before paying."
        response = self.pay(card_name="")
        for text in ("price changed", "copy left"):
            self.assertNotContains(response, text, status_code=400)
        SaleItem.objects.filter(pk=self.item.pk).update(stock=1)
        response = self.pay(card_name="")
        self.assertContains(response, stock, status_code=400)
        self.assertNotContains(response, "price changed", status_code=400)
        SaleItem.objects.filter(pk=self.item.pk).update(stock=5, price="30.00")
        response = self.pay(card_name="")
        self.assertContains(response, price, status_code=400)
        self.assertNotContains(response, "copy left", status_code=400)
        SaleItem.objects.filter(pk=self.item.pk).update(stock=1)
        response = self.pay(card_name="")
        self.assertContains(response, "Only 1 copy left.", status_code=400)
        self.assertContains(response, price, status_code=400)
        self.assert_no_card_secrets(response)

    def test_card_details_are_not_saved(self):
        self.pay()
        order = Order.objects.get()
        self.assertEqual(order.card_last4, "3456")
        saved = [str(value) for value in Order.objects.values().get().values()]
        saved += [str(value) for key, value in self.client.session.items() if not key.startswith("_auth")]
        for secret in ("1234", "9012", "Zed", "12 / 30", "12/30", "987"):
            self.assertFalse([value for value in saved if secret in value], secret)

    def test_tampered_hidden_fields_are_a_400(self):
        for change in ({"quantity": "6"}, {"quantity": "x"}, {"checkout_token": "nope"},
                       {"expected_total": "NaN"}, {"expected_total": "1e999"}, {"expected_total": ""}):
            with self.subTest(change=change):
                response = self.pay(**change)
                self.assertContains(response, "Start the checkout again", status_code=400)
                self.assert_no_card_secrets(response)
        self.assertFalse(Order.objects.exists())

    def test_payment_redirects_to_receipt(self):
        response = self.pay()
        order = Order.objects.get()
        receipt = reverse("shop:receipt", args=[order.pk])
        self.assertRedirects(response, receipt, fetch_redirect_response=False)
        for _ in range(2):
            page = self.client.get(receipt)
            for text in ("Demo receipt", order.number, "Paid", "Database Workshop", "$24.95", "$49.90",
                         "GST included", "$4.54", "Card ending 3456", "24 December 2026",
                         "Pick up at the Melbourne library. Bring photo ID."):
                self.assertContains(page, text)
            self.assertNotContains(page, "deliver")
        self.assertEqual(Order.objects.count(), 1)
        other = User.objects.create_user("20000003")
        other.groups.add(*self.member.groups.all())
        self.client.force_login(other)
        self.assertContains(self.client.get(receipt), "Page unavailable", status_code=404)

    def test_repeated_payment_returns_the_first_receipt(self):
        first = self.pay()
        SaleItem.objects.filter(pk=self.item.pk).update(price=Decimal("30.00"), stock=0)
        again = self.pay()
        self.assertRedirects(again, first.url, fetch_redirect_response=False)
        self.assertEqual(Order.objects.count(), 1)

    def test_sold_out_and_changed_price(self):
        SaleItem.objects.filter(pk=self.item.pk).update(price=Decimal("30.00"))
        response = self.pay()
        self.assertContains(response, "The price changed to $30.00 each.", status_code=409)
        self.assertContains(response, "Pay $60.00", status_code=409)
        self.assertContains(response, 'name="expected_total" value="60.00"', status_code=409)
        self.assertContains(response, f'name="checkout_token" value="{TOKEN}"', status_code=409)

        SaleItem.objects.filter(pk=self.item.pk).update(stock=1)
        response = self.pay(expected_total="60.00")
        self.assertContains(response, "Only 1 copy left.", status_code=409)
        self.assertContains(response, "Pay $30.00", status_code=409)

        SaleItem.objects.filter(pk=self.item.pk).update(stock=0)
        for response in (self.client.get(self.url), self.pay(), self.pay(card_name="")):
            self.assertContains(response, "This book is sold out.", status_code=409)
            self.assertNotContains(response, 'name="card_number"', status_code=409)
        self.assertFalse(Order.objects.exists())

    def test_used_token_gets_a_new_one(self):
        self.pay()
        response = self.pay(quantity="1", expected_total="24.95")
        self.assertContains(response, "already used for a different order", status_code=409)
        self.assertNotContains(response, TOKEN, status_code=409)
        self.assertEqual(Order.objects.count(), 1)


class ShopListTests(PageTestCase):
    def test_visitor_sees_price_stock_and_buy(self):
        self.client.logout()
        response = self.client.get(reverse("shop:list"))
        for text in ("Database Workshop", "$24.95", "5 left", f'href="{self.url}?quantity=1"'):
            self.assertContains(response, text)

    def test_search_library_filter_and_sold_out(self):
        SaleItem.objects.filter(pk=self.item.pk).update(stock=0)
        for query in ("database", "ellis", "comput"):
            response = self.client.get(reverse("shop:list"), {"q": query})
            self.assertContains(response, "Sold out")
            self.assertNotContains(response, f'href="{self.url}')
        for params in ({"q": "nothing"}, {"campus": "S"}):
            self.assertNotContains(self.client.get(reverse("shop:list"), params), "Database Workshop")
        self.assertContains(self.client.get(reverse("shop:list"), {"campus": "bad"}), "Database Workshop")

    def test_twenty_per_page(self):
        for number in range(20):
            title = BookTitle.objects.create(catalogue_code=f"P-{number}", title=f"Page book {number}")
            self.put_on_sale(title=title)
        self.assertEqual(len(self.client.get(reverse("shop:list")).context["page"]), 20)

    def test_staff_are_refused(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("shop:list")).status_code, 403)

    def test_shop_links(self):
        link = f'href="{reverse("shop:list")}"'
        self.assertContains(self.client.get(reverse("member_dashboard")), link)
        self.client.logout()
        self.assertContains(self.client.get(reverse("home")), link, count=2)


class CatalogueBuyLinkTests(PageTestCase):
    def add_title(self, number, stock):
        title = BookTitle.objects.create(catalogue_code=f"C-{number}", title=f"Catalogue book {number}")
        BookCopy.objects.create(title=title, campus="M", code=f"BC-{number}", location="Shelf")
        return self.put_on_sale(title=title, stock=stock)

    def test_row_shows_buy_only_when_that_library_has_stock(self):
        BookCopy.objects.create(title=self.title, campus="M", code="BC-M", location="Shelf")
        BookCopy.objects.create(title=self.title, campus="S", code="BC-S", location="Shelf")
        sold_out = self.add_title(1, 0)
        response = self.client.get(reverse("circulation:catalogue"))
        self.assertContains(response, f'href="{self.url}?quantity=1" aria-label="Buy for $24.95: Database Workshop">Buy for $24.95</a>')
        self.assertNotContains(response, reverse("shop:checkout", args=[sold_out.pk]))
        self.assertNotContains(self.client.get(reverse("circulation:catalogue"), {"campus": "S"}), "Buy for")

    def test_no_query_per_row(self):
        def queries():
            with CaptureQueriesContext(connection) as context:
                self.client.get(reverse("circulation:catalogue"))
            return sum("shop_saleitem" in query["sql"] for query in context.captured_queries)

        self.add_title(1, 2)
        self.add_title(2, 2)
        self.assertEqual(queries(), 1)


class VisitorJourneyTests(PageTestCase):
    def test_visitor_buy_returns_to_checkout_after_sign_up(self):
        self.client.logout()
        checkout = f"{self.url}?quantity=2"
        response = self.client.get(checkout)
        login = f"{reverse('login')}?next={quote(checkout)}"
        self.assertRedirects(response, login, fetch_redirect_response=False)
        signup = f"{reverse('signup')}?next={quote(checkout)}"
        self.assertContains(self.client.get(login), f'href="{signup}"')
        response = self.client.post(signup, {
            "first_name": "Mei", "last_name": "Chen", "email": "mei.chen@example.com",
            "address": "1 Example Street, Melbourne VIC 3000", "phone": "",
            "password1": "Harbour-Lantern-58", "password2": "Harbour-Lantern-58", "next": checkout,
        })
        welcome = self.client.get(response.url)
        self.assertContains(welcome, f'href="{escape(checkout)}"')
        self.assertContains(self.client.get(checkout), "Pay $49.90")
