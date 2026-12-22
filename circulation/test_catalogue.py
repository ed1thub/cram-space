from datetime import timedelta
from uuid import uuid4
from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import BookCopy, BookHold, BookLoan, BookTitle


class CirculationTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        students = Group.objects.create(name="Student")
        staff = Group.objects.create(name="Staff")
        cls.student = User.objects.create_user("student")
        cls.student.groups.add(students)
        cls.other = User.objects.create_user("private-borrower")
        cls.other.groups.add(students)
        cls.staff = User.objects.create_user("staff")
        cls.staff.groups.add(staff)
        cls.title = BookTitle.objects.create(
            catalogue_code="CAT-01", title="Database Workshop", author="Ellis", subject="Computing"
        )
        cls.copy = BookCopy.objects.create(title=cls.title, code="M-01", campus="M", location="Shelf A")
        cls.sydney = BookCopy.objects.create(title=cls.title, code="S-01", campus="S", location="Shelf A")

    def url(self, name, *args):
        return reverse(f"circulation:{name}", args=args)


class CatalogueTests(CirculationTestCase):
    def setUp(self):
        self.client.force_login(self.student)

    def test_filter_campus_title_author_subject(self):
        for query in ("Database", "Ellis", "Computing"):
            response = self.client.get(self.url("catalogue"), {"q": query, "campus": "S"})
            self.assertContains(response, self.title.title)
            row = response.context["page"].object_list[0]
            self.assertEqual(row.available_count, 1)

    def test_valid_empty_and_invalid_campus(self):
        self.assertContains(self.client.get(self.url("catalogue"), {"q": "nothing"}), "No matching titles")
        self.assertEqual(self.client.get(self.url("catalogue"), {"campus": "X"}).status_code, 400)

    def test_counts_omit_borrower(self):
        at = timezone.now()
        BookLoan.objects.create(copy=self.copy, student=self.other, checked_out_at=at, due_at=at+timedelta(days=14))
        self.copy.status = BookCopy.Status.ON_LOAN
        self.copy.save()
        response = self.client.get(self.url("catalogue"), {"campus": "M"})
        row = response.context["page"].object_list[0]
        self.assertEqual((row.available_count, row.loan_count), (0, 1))
        self.assertNotContains(response, self.other.username)
        self.assertIn("no-store", response.headers["Cache-Control"])


class InventoryTests(CirculationTestCase):
    def setUp(self):
        self.client.force_login(self.staff)

    def test_staff_add_edit_copy_and_title(self):
        response = self.client.post(self.url("staff-title-add"), {
            "catalogue_code": "NEW", "title": "New book", "author": "Author", "subject": "Research",
            "registration_token": uuid4(),
        })
        self.assertEqual(response.status_code, 302)
        title = BookTitle.objects.get(catalogue_code="NEW")
        response = self.client.post(self.url("staff-title-edit", title.pk), {
            "catalogue_code": "CHANGED", "title": "Edited", "author": "Author", "subject": "Research"
        })
        self.assertEqual(response.status_code, 302)
        title.refresh_from_db()
        self.assertEqual((title.catalogue_code, title.title), ("NEW", "Edited"))
        self.assertEqual(self.client.post(self.url("staff-copy-add"), {
            "code": "NEW-COPY", "title": title.pk, "campus": "M", "location": "Shelf"
        }).status_code, 302)
        copy = BookCopy.objects.get(code="NEW-COPY")
        self.assertEqual(self.client.post(self.url("staff-copy-edit", copy.pk), {
            "code": "CHANGED", "title": self.title.pk, "campus": "S", "location": "Desk"
        }).status_code, 302)
        copy.refresh_from_db()
        self.assertEqual((copy.code, copy.title_id, copy.campus, copy.location), ("NEW-COPY", title.pk, "M", "Desk"))

    def test_duplicate_inventory_code_controlled(self):
        response = self.client.post(self.url("staff-copy-add"), {
            "code": self.copy.code, "title": self.title.pk, "campus": "M", "location": "Shelf"
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(BookCopy.objects.filter(code=self.copy.code).count(), 1)

    def test_retire_available_only(self):
        url = self.url("staff-copy-status", self.copy.pk)
        self.assertEqual(self.client.post(url, {"status": "unavailable"}).status_code, 302)
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, BookCopy.Status.UNAVAILABLE)
        self.assertEqual(self.client.post(url, {"status": "available"}).status_code, 302)
        for status in (BookCopy.Status.HELD, BookCopy.Status.ON_LOAN):
            BookCopy.objects.filter(pk=self.copy.pk).update(status=status)
            self.assertEqual(self.client.post(url, {"status": "unavailable"}).status_code, 409)
