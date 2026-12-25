from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.db import OperationalError, connection
from django.test import Client, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking
from circulation.models import BookCopy, BookHold, BookTitle
from rooms.library_policy import library_day_bounds
from rooms.models import Room, Slot


class ApplicationErrorPageTests(TransactionTestCase):
    # Real autocommit: a failed write must leave the connection usable for the page.
    def setUp(self):
        students = Group.objects.create(name="Member")
        staff = Group.objects.create(name="Staff")
        self.student = User.objects.create_user("error_student")
        self.student.groups.add(students)
        self.staff = User.objects.create_user("error_staff")
        self.staff.groups.add(staff)
        self.mixed = User.objects.create_user("error_mixed")
        self.mixed.groups.add(students, staff)
        self.roleless = User.objects.create_user("error_roleless")
        room = Room.objects.create(library_code="ML-01", name="ML-01", location="Library", capacity=2)
        opens, _ = library_day_bounds(timezone.localdate() + timedelta(days=2), "M")
        starts_at = opens.replace(hour=10)
        slot = Slot.objects.create(room=room, starts_at=starts_at, ends_at=starts_at + timedelta(hours=1))
        self.booking = Booking.objects.create(slot=slot, student=self.student, party_size=1)
        self.title = BookTitle.objects.create(catalogue_code="ERR-1", title="Errors", author="A", subject="S")
        BookCopy.objects.create(title=self.title, code="ERR-1-1", campus="M", location="Shelf")

    def test_denied_role_gets_a_private_page_with_navigation(self):
        for user, url in ((self.student, "rooms:staff-schedule"), (self.staff, "bookings:history")):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.get(reverse(url))
                self.assertContains(response, "Access denied", status_code=403)
                self.assertContains(response, "Return to dashboard", status_code=403)
                self.assertContains(response, f'action="{reverse("logout")}"', status_code=403)
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_account_without_one_role_can_sign_out(self):
        for user in (self.mixed, self.roleless):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.get(reverse("home"))
                self.assertContains(response, f'action="{reverse("logout")}"', status_code=403)
                # The dashboard would only return the same denial to this account.
                self.assertNotContains(response, "Return to dashboard", status_code=403)

    def test_locked_database_returns_a_retry_page_without_saving(self):
        def locked(execute, sql, params, many, context):
            if sql.startswith(("INSERT", "UPDATE")):
                raise OperationalError("database is locked")
            return execute(sql, params, many, context)

        requests = (
            (self.student, reverse("bookings:cancel", args=[self.booking.pk]), {}),
            (self.student, reverse("bookings:check-in", args=[self.booking.pk]), {}),
            (self.staff, reverse("bookings:staff-release", args=[self.booking.pk]),
             {"vacancy_confirmed": "on", "reason": "Room vacant"}),
            (self.student, reverse("circulation:request-hold", args=[self.title.pk]),
             {"campus": "M", "request_token": uuid4()}),
        )
        for user, url, data in requests:
            with self.subTest(url=url):
                self.client.force_login(user)
                with connection.execute_wrapper(locked):
                    response = self.client.post(url, data)
                self.assertContains(response, "not saved", status_code=503)
                self.assertIn("no-store", response.headers["Cache-Control"])
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RESERVED)
        self.assertFalse(BookHold.objects.exists())

    def test_button_address_opened_after_login_explains_itself(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("circulation:request-hold", args=[self.title.pk]))
        self.assertContains(response, "Nothing was changed.", status_code=405)
        self.assertContains(response, "Return to dashboard", status_code=405)
        self.assertEqual(response.headers["Allow"], "POST")
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_expired_form_gets_the_project_page(self):
        response = Client(enforce_csrf_checks=True).post(reverse("login"), {"username": "a", "password": "b"})
        self.assertContains(response, "Nothing was changed.", status_code=403)
        self.assertContains(response, f'href="{reverse("home")}"', status_code=403)
        self.assertNotContains(response, "CSRF", status_code=403)

    def test_other_database_errors_are_not_hidden(self):
        self.client.force_login(self.student)
        with patch("bookings.views.render_booking", side_effect=OperationalError("no such table")):
            with self.assertRaisesMessage(OperationalError, "no such table"):
                self.client.get(reverse("bookings:detail", args=[self.booking.pk]))
