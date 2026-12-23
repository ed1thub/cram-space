from datetime import timedelta

from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils.timezone import now

from rooms.models import Room, Slot

from .models import Booking


class BookingAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        students, _ = Group.objects.get_or_create(name="Student")
        staff, _ = Group.objects.get_or_create(name="Staff")
        users = get_user_model()
        cls.owner = users.objects.create_user(
            username="booking_owner", password="fictional-owner-pass-42"
        )
        cls.owner.groups.add(students)
        cls.other = users.objects.create_user(username="another_student")
        cls.other.groups.add(students)
        cls.staff = users.objects.create_user(username="booking_staff")
        cls.staff.groups.add(staff)
        cls.mixed = users.objects.create_user(username="mixed_roles")
        cls.mixed.groups.add(students, staff)
        cls.roleless = users.objects.create_user(username="no_application_role")

        cls.slot_start = now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
        own_room = Room.objects.create(name="Owner room", location="Level 1", capacity=4)
        other_room = Room.objects.create(name="Other booking room", location="Level 2", capacity=6)
        cls.own = cls.create_booking(cls.owner, own_room, cls.slot_start)
        cls.foreign = cls.create_booking(cls.other, other_room, cls.slot_start)

    @classmethod
    def create_booking(cls, student, room, start, status=Booking.Status.RESERVED):
        slot = Slot.objects.create(room=room, starts_at=start, ends_at=start + timedelta(hours=1))
        return Booking.objects.create(student=student, slot=slot, status=status)

    def setUp(self):
        self.history = reverse("bookings:history")
        self.client.force_login(self.owner)

    def test_student_dashboard_links_to_owner_scoped_history_and_detail(self):
        dashboard = self.client.get(reverse("student_dashboard"))
        self.assertContains(dashboard, self.history)

        history = self.client.get(self.history)
        own_url = reverse("bookings:detail", args=[self.own.pk])
        self.assertContains(history, own_url)
        self.assertContains(history, "Owner room")
        self.assertContains(history, "Level 1")
        self.assertNotContains(history, reverse("bookings:detail", args=[self.foreign.pk]))
        self.assertNotContains(history, "Other booking room")
        self.assertContains(self.client.get(own_url), "Owner room")
        self.assertIn("no-store", history.headers["Cache-Control"])

    def test_student_cannot_read_or_cancel_another_students_booking(self):
        self.assertEqual(self.client.get(reverse("staff_dashboard")).status_code, 403)
        for booking_id in (self.foreign.pk, self.foreign.pk + 1000):
            with self.subTest(booking_id=booking_id):
                self.assertEqual(
                    self.client.get(reverse("bookings:detail", args=[booking_id])).status_code,
                    404,
                )
                self.assertEqual(
                    self.client.post(reverse("bookings:cancel", args=[booking_id])).status_code,
                    404,
                )

        self.foreign.refresh_from_db()
        self.assertEqual(self.foreign.status, Booking.Status.RESERVED)
        self.assertIsNone(self.foreign.cancelled_at)

    @override_settings(DEBUG=True)
    def test_unavailable_booking_uses_private_application_error_page(self):
        for booking_id in (self.foreign.pk, self.foreign.pk + 1000):
            with self.subTest(booking_id=booking_id):
                response = self.client.get(reverse("bookings:detail", args=[booking_id]))
                self.assertContains(response, "Page unavailable", status_code=404)
                self.assertTemplateUsed(response, "404.html")
                self.assertNotContains(response, "Other booking room", status_code=404)
                self.assertNotContains(response, "Using the URLconf", status_code=404)
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_non_student_roles_cannot_open_or_cancel_a_booking(self):
        for user in (self.staff, self.mixed, self.roleless):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.history).status_code, 403)
                self.assertEqual(
                    self.client.get(reverse("bookings:detail", args=[self.own.pk])).status_code,
                    403,
                )
                self.assertEqual(
                    self.client.post(reverse("bookings:cancel", args=[self.own.pk])).status_code,
                    403,
                )
        self.own.refresh_from_db()
        self.assertEqual(self.own.status, Booking.Status.RESERVED)
        self.assertIsNone(self.own.cancelled_at)

    def test_actual_login_and_logout_gate_booking_and_json_requests(self):
        self.client.logout()
        login_url = reverse("login")
        api = reverse("availability-api")
        filters = {"date": "2027-01-05", "min_capacity": 1}
        self.assertRedirects(self.client.get(self.history), f"{login_url}?next={self.history}")
        self.assertEqual(self.client.get(api, filters).status_code, 403)

        self.client.post(login_url, {"username": self.owner.username, "password": "invalid"})
        self.assertNotIn(SESSION_KEY, self.client.session)
        response = self.client.post(login_url, {
            "username": self.owner.username,
            "password": "fictional-owner-pass-42",
        })
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/"), reverse("student_dashboard"))
        self.assertEqual(self.client.get(self.history).status_code, 200)
        self.assertEqual(self.client.get(api, filters).status_code, 200)

        self.client.post(reverse("logout"))
        self.assertRedirects(self.client.get(self.history), f"{login_url}?next={self.history}")
        self.assertEqual(self.client.get(api, filters).status_code, 403)
        cancel = reverse("bookings:cancel", args=[self.own.pk])
        self.assertRedirects(self.client.post(cancel), f"{login_url}?next={cancel}")
        self.own.refresh_from_db()
        self.assertEqual(self.own.status, Booking.Status.RESERVED)

    def test_owner_can_cancel_once_and_the_booking_stays_in_history(self):
        url = reverse("bookings:cancel", args=[self.own.pk])
        detail = reverse("bookings:detail", args=[self.own.pk])

        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), detail)
        self.own.refresh_from_db()
        cancelled_at = self.own.cancelled_at
        self.assertIsNotNone(cancelled_at)
        self.assertEqual(self.own.status, Booking.Status.CANCELLED)
        self.assertContains(self.client.get(self.history), "Cancelled")
        self.assertRedirects(self.client.post(url), detail)
        self.own.refresh_from_db()
        self.assertEqual(self.own.cancelled_at, cancelled_at)

    def test_past_bookings_are_paged_and_current_ones_stay_visible(self):
        Booking.objects.bulk_create([
            Booking(slot=self.own.slot, student=self.owner, status=Booking.Status.CANCELLED) for _ in range(16)
        ])
        for page, count in ((1, 15), (2, 1)):
            with self.subTest(page=page):
                response = self.client.get(self.history, {"page": page})
                self.assertEqual(response.context["active_bookings"], [self.own])
                self.assertEqual(len(response.context["past_bookings"]), count)
                self.assertContains(response, f"Page {page} of 2")

    def test_owner_cannot_cancel_a_started_or_checked_in_booking(self):
        room = self.own.slot.room
        past = self.create_booking(self.owner, room, self.slot_start - timedelta(days=2))
        checked_in = self.create_booking(
            self.owner, room, self.slot_start + timedelta(hours=1), Booking.Status.CHECKED_IN
        )

        for booking, expected in ((past, Booking.Status.RESERVED), (checked_in, Booking.Status.CHECKED_IN)):
            with self.subTest(booking=booking.pk):
                url = reverse("bookings:cancel", args=[booking.pk])
                self.assertEqual(self.client.post(url).status_code, 409)
                booking.refresh_from_db()
                self.assertEqual(booking.status, expected)
                self.assertIsNone(booking.cancelled_at)

    def test_owner_cancellation_requires_a_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        url = reverse("bookings:cancel", args=[self.own.pk])
        detail = reverse("bookings:detail", args=[self.own.pk])

        self.assertEqual(client.post(url).status_code, 403)
        self.own.refresh_from_db()
        self.assertEqual(self.own.status, Booking.Status.RESERVED)
        self.assertIsNone(self.own.cancelled_at)

        client.get(detail)
        self.assertRedirects(
            client.post(url, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value}),
            detail,
        )
