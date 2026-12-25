from decimal import Decimal
from io import StringIO
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from circulation.models import BookCopy, BookTitle

from .models import SaleItem
from .services import ShopError, save_sale_item


class ShopTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        members = Group.objects.create(name="Member")
        staff = Group.objects.create(name="Staff")
        cls.member = User.objects.create_user("20000001")
        cls.member.groups.add(members)
        cls.staff = User.objects.create_user("20000002")
        cls.staff.groups.add(staff)
        cls.title = BookTitle.objects.create(
            catalogue_code="SHOP-1", title="Database Workshop", author="Ellis", subject="Computing"
        )

    def put_on_sale(self, stock=5, price="20.00", campus="M", title=None):
        return SaleItem.objects.create(
            title=title or self.title, campus=campus, price=Decimal(price), stock=stock
        )

    def save(self, *, price="20.00", stock_change=0, campus="M", title_id=None, staff=None, token=None, shown_price=None):
        return save_sale_item(
            staff or self.staff, title_id=title_id or self.title.pk, campus=campus,
            price=Decimal(price), stock_change=stock_change, token=token,
            shown_price=shown_price and Decimal(shown_price),
        )


class StockServiceTests(ShopTestCase):
    def test_new_title_and_library_creates_the_item(self):
        item = self.save(stock_change=4)
        self.assertEqual((item.campus, item.stock, item.price), ("M", 4, Decimal("20.00")))

    def test_stock_change_adds_to_current_stock(self):
        item = self.put_on_sale(stock=5)
        self.save(price="22.50", stock_change=3)
        item.refresh_from_db()
        self.assertEqual((item.stock, item.price), (8, Decimal("22.50")))

    def test_sale_made_while_the_form_is_open_is_kept(self):
        item = self.put_on_sale(stock=5)
        SaleItem.objects.filter(pk=item.pk).update(stock=4)
        self.save(stock_change=3, token=uuid4())
        item.refresh_from_db()
        self.assertEqual(item.stock, 7)

    def test_repeated_submit_adds_stock_once(self):
        token = uuid4()
        self.save(stock_change=3, token=token)
        self.assertEqual(self.save(stock_change=3, token=token).stock, 3)
        self.assertEqual(SaleItem.objects.get().stock, 3)
        with self.assertRaises(ShopError):
            self.save(stock_change=4, token=token)
        self.assertEqual(SaleItem.objects.get().stock, 3)

    def test_stock_cannot_go_below_zero(self):
        item = self.put_on_sale(stock=2)
        token = uuid4()
        with self.assertRaises(ShopError):
            self.save(price="30.00", stock_change=-3, token=token)
        item.refresh_from_db()
        self.assertEqual((item.stock, item.price), (2, Decimal("20.00")))
        # A rejected save does not use up the form's token.
        self.assertEqual(self.save(stock_change=-2, token=token).stock, 0)

    def test_price_must_be_positive(self):
        for price in ("0", "-1", "10000.00", "1.005", "NaN", "Infinity", "1e999"):
            with self.subTest(price=price), self.assertRaises(ShopError):
                self.save(price=price, stock_change=1)
        self.assertFalse(SaleItem.objects.exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.put_on_sale(price="0")

    def test_stock_change_must_be_a_whole_number_in_range(self):
        for stock_change in (1.5, Decimal("2.5"), 10001, -10001, 10**30):
            with self.subTest(stock_change=stock_change), self.assertRaisesMessage(ShopError, "whole number"):
                self.save(stock_change=stock_change)
        self.assertFalse(SaleItem.objects.exists())
        self.assertEqual(self.save(stock_change=10000).stock, 10000)

    def test_price_left_as_shown_keeps_a_newer_price(self):
        item = self.put_on_sale(stock=5, price="30.00")
        token = uuid4()
        for _ in range(2):
            self.save(price="20.00", shown_price="20.00", stock_change=1, token=token)
        item.refresh_from_db()
        self.assertEqual((item.price, item.stock), (Decimal("30.00"), 6))
        self.assertEqual(self.save(price="25.00", shown_price="20.00").price, Decimal("25.00"))

    def test_unknown_library_and_missing_title_are_rejected(self):
        for kwargs in ({"campus": "X"}, {"title_id": self.title.pk + 100}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ShopError):
                self.save(stock_change=1, **kwargs)
        self.assertFalse(SaleItem.objects.exists())

    def test_members_cannot_manage_stock(self):
        with self.assertRaises(PermissionDenied):
            self.save(stock_change=1, staff=self.member)
        self.assertFalse(SaleItem.objects.exists())

    def test_sale_stock_does_not_change_lending_copies(self):
        BookCopy.objects.create(title=self.title, code="M-01", campus="M", location="Shelf A")
        before = list(BookCopy.objects.values_list("code", "status"))
        self.save(stock_change=5)
        self.save(stock_change=-2)
        self.assertEqual(list(BookCopy.objects.values_list("code", "status")), before)


class StaffShopPageTests(ShopTestCase):
    url = "/shop/staff/"

    def setUp(self):
        self.client.force_login(self.staff)

    def data(self, **changes):
        return {"price": "20.00", "stock_change": "3", "token": str(uuid4()), **changes}

    def test_members_cannot_manage_stock(self):
        item = self.put_on_sale()
        self.client.force_login(self.member)
        add = self.data(title=self.title.pk, campus="S")
        for response in (
            self.client.get(self.url),
            self.client.post(self.url, add),
            self.client.post(reverse("shop:staff-item", args=[item.pk]), self.data()),
        ):
            self.assertEqual(response.status_code, 403)
        self.assertEqual(list(SaleItem.objects.values_list("campus", "stock")), [("M", 5)])
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}",
                             fetch_redirect_response=False)

    def test_staff_put_a_title_on_sale_once_even_if_submitted_twice(self):
        self.assertEqual(reverse("shop:staff"), self.url)
        data = self.data(title=self.title.pk, campus="S")
        for _ in range(2):
            self.assertRedirects(self.client.post(self.url, data), f"{self.url}?tab=stock")
        self.assertEqual(list(SaleItem.objects.values_list("campus", "stock")), [("S", 3)])
        page = self.client.get(self.url, {"tab": "stock"})
        self.assertContains(page, "Database Workshop")
        self.assertContains(page, "$20.00")
        self.assertContains(page, "3 in stock")
        self.assertContains(page, "Add or remove copies")
        self.assertContains(page, "Book shop")
        self.assertIn("no-store", page.headers["Cache-Control"])

    def test_staff_change_price_and_stock_and_keep_their_filters(self):
        item = self.put_on_sale()
        url = f"{reverse('shop:staff-item', args=[item.pk])}?tab=stock&q=data&campus=M"
        response = self.client.post(url, self.data(price="25.00", stock_change="-2"), follow=True)
        self.assertRedirects(response, f"{self.url}?tab=stock&q=data&campus=M")
        self.assertContains(response, "Saved Database Workshop")
        item.refresh_from_db()
        self.assertEqual((item.stock, item.price), (3, Decimal("25.00")))
        self.assertEqual(self.client.get(reverse("shop:staff-item", args=[item.pk])).status_code, 405)

    def test_restock_from_an_old_page_keeps_the_newer_price(self):
        item = self.put_on_sale(price="20.00")
        page = self.client.get(self.url, {"tab": "stock"})
        form = page.context["page"][0].form
        self.assertContains(page, 'name="shown_price" value="20.00"')
        SaleItem.objects.filter(pk=item.pk).update(price=Decimal("30.00"))
        self.client.post(reverse("shop:staff-item", args=[item.pk]),
                         self.data(price=form["price"].value(), shown_price=form["shown_price"].value()))
        item.refresh_from_db()
        self.assertEqual((item.price, item.stock), (Decimal("30.00"), 8))

    def test_rejected_changes_show_why_and_save_nothing(self):
        item = self.put_on_sale(stock=2)
        url = reverse("shop:staff-item", args=[item.pk])
        for changes, status, text in (
            ({"stock_change": "-3"}, 409, "Stock cannot go below zero."),
            ({"price": "0"}, 400, "greater than or equal to 0.01"),
            ({"token": "nonsense"}, 400, "Enter a valid UUID."),
        ):
            with self.subTest(changes=changes):
                self.assertContains(self.client.post(url, self.data(**changes)), text, status_code=status)
        missing = self.client.post(self.url, self.data(title=self.title.pk + 100, campus="X"))
        self.assertContains(missing, "Select a valid choice", status_code=400)
        item.refresh_from_db()
        self.assertEqual((item.stock, item.price, SaleItem.objects.count()), (2, Decimal("20.00"), 1))
        self.assertEqual(self.client.post(reverse("shop:staff-item", args=[item.pk + 100]), self.data()).status_code, 404)

    def test_list_filters_by_library_and_title_and_pages(self):
        for number in range(26):
            title = BookTitle.objects.create(
                catalogue_code=f"PAGE-{number:02}", title=f"Volume {number:02}", author="A", subject="S"
            )
            self.put_on_sale(title=title)
        self.put_on_sale(campus="S")

        def names(**query):
            page = self.client.get(self.url, {"tab": "stock", **query}).context["page"]
            return [item.title.title for item in page]

        self.assertEqual(len(names()), 25)
        self.assertEqual(names(page=2), ["Volume 24", "Volume 25"])
        self.assertEqual(names(campus="S"), ["Database Workshop"])
        self.assertEqual(names(q="volume 07"), ["Volume 07"])
        self.assertEqual(names(q="volume", campus="S"), [])


class SeedShopTests(TestCase):
    def seed(self):
        call_command("seed_shop", stdout=StringIO())

    def test_seed_shop_needs_the_demo_titles(self):
        with self.assertRaisesMessage(CommandError, "seed_books"):
            self.seed()
        self.assertFalse(SaleItem.objects.exists())

    def test_seed_shop_is_repeatable(self):
        call_command("seed_books", stdout=StringIO())
        self.seed()
        self.assertEqual(SaleItem.objects.count(), 8)
        self.assertEqual(SaleItem.objects.filter(campus="S").count(), 4)
        first = SaleItem.objects.order_by("pk").first()
        SaleItem.objects.filter(pk=first.pk).update(price=Decimal("1.50"), stock=0)
        self.seed()
        first.refresh_from_db()
        self.assertEqual((SaleItem.objects.count(), first.price, first.stock), (8, Decimal("1.50"), 0))
