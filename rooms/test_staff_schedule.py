from datetime import UTC, datetime, time, timedelta
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.db.models import DateTimeField, Value
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking, ReleaseEvent

from .forms import RoomForm
from .models import Room, Slot


class StaffScheduleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        staff_group = Group.objects.create(name="Staff")
        student_group = Group.objects.create(name="Student")
        cls.staff = User.objects.create_user(username="schedule_staff")
        cls.staff.groups.add(staff_group)
        cls.student = User.objects.create_user(username="schedule_student")
        cls.student.groups.add(student_group)
        cls.mixed = User.objects.create_user(username="schedule_mixed")
        cls.mixed.groups.add(student_group, staff_group)
        cls.room = Room.objects.create(name="Study room", location="Level 1", capacity=4, library_code="ML-08")
        tomorrow = timezone.localdate() + timedelta(days=1)
        cls.slot = cls.create_slot(timezone.make_aware(datetime.combine(tomorrow, time(9))))

    @classmethod
    def create_slot(cls, starts_at, *, blocked=False):
        return Slot.objects.create(
            room=cls.room,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=1),
            is_blocked=blocked,
        )

    def setUp(self):
        self.client.force_login(self.staff)
        self.schedule_url = "/rooms/staff/"
        self.room_add_url = "/rooms/staff/rooms/add/"
        self.room_edit_url = f"/rooms/staff/rooms/{self.room.pk}/edit/"
        self.slot_add_url = "/rooms/staff/slots/add/"
        self.slot_status_url = f"/rooms/staff/slots/{self.slot.pk}/status/"
        self.slot_date = timezone.localdate(self.slot.starts_at).isoformat()
        self.today_schedule = reverse("rooms:staff-schedule", query={"date": timezone.localdate(), "campus": "M"})

    def test_dashboard_links_to_schedule_for_the_selected_melbourne_date(self):
        next_day = self.create_slot(self.slot.starts_at + timedelta(days=1))
        dashboard = self.client.get(reverse("staff_dashboard"))
        self.assertContains(dashboard, f'href="{self.schedule_url}"')
        response = self.client.get(self.schedule_url, {"date": self.slot_date})
        self.assertContains(response, f'action="{self.slot_status_url}"')
        self.assertNotContains(response, f'/slots/{next_day.pk}/status/')
        self.assertContains(response, f'href="{self.room_edit_url}?date={self.slot_date}"')

    def test_staff_adds_room_and_edits_details_without_changing_existing_booking(self):
        booking = Booking.objects.create(slot=self.slot, student=self.student)
        room_data = {"name": "Project room", "location": "Level 3", "library_code": "ML-16"}
        self.assertRedirects(self.client.post(self.room_add_url, room_data), self.today_schedule)
        self.assertTrue(Room.objects.filter(**room_data).exists())

        room_data["location"] = "Level 2"
        self.assertRedirects(self.client.post(self.room_edit_url, room_data), self.today_schedule)
        self.room.refresh_from_db()
        self.assertEqual(
            (self.room.name, self.room.location, self.room.capacity),
            ("Project room", "Level 2", 4),
        )
        booking.refresh_from_db()
        self.assertEqual(
            (booking.slot_id, booking.student_id, booking.status),
            (self.slot.pk, self.student.pk, Booking.Status.RESERVED),
        )

    def test_unknown_codes_are_rejected_and_coded_rooms_cannot_be_reassigned(self):
        response = self.client.post(self.room_add_url, {
            "name": "Invalid", "location": "L1", "library_code": "ML-21",
        })
        self.assertContains(response, "Use a library code", status_code=200)
        self.assertEqual(Room.objects.count(), 1)
        self.client.post(self.room_edit_url, {
            "name": "Study room", "location": "L1", "library_code": "SL-16", "capacity": 6,
        })
        self.room.refresh_from_db()
        self.assertEqual((self.room.library_code, self.room.capacity), ("ML-08", 4))

    def test_room_creation_handles_a_unique_constraint_conflict(self):
        original_validate = RoomForm.is_valid

        def validate(form):
            valid = original_validate(form)
            if valid:
                Room.objects.create(library_code="ML-16", name="Already registered", location="Library", capacity=6)
            return valid

        with patch.object(RoomForm, "is_valid", validate):
            response = self.client.post(self.room_add_url, {
                "name": "Project room", "location": "Library", "library_code": "ML-16",
            })
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "library_code", "This library room code is already registered.")
        self.assertEqual(Room.objects.get(library_code="ML-16").name, "Already registered")

    def test_slot_creation_enforces_hourly_grid_and_rejects_overlap(self):
        start = timezone.localtime(self.slot.starts_at + timedelta(hours=1))
        data = {"room": self.room.pk, "starts_at": start.strftime("%Y-%m-%dT%H:%M")}
        response = self.client.post(self.slot_add_url, data, follow=True)
        self.assertContains(response, "Slot added.")
        created = Slot.objects.get(starts_at=start)
        self.assertEqual(created.ends_at, start.astimezone(UTC) + timedelta(hours=1))
        self.assertFalse(created.is_blocked)

        for invalid_start in (start, start + timedelta(minutes=30)):
            with self.subTest(start=invalid_start):
                data["starts_at"] = invalid_start.strftime("%Y-%m-%dT%H:%M")
                response = self.client.post(self.slot_add_url, data)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
        self.assertEqual(Slot.objects.count(), 2)

    def test_selected_room_context_survives_staff_form_navigation(self):
        query = {"room": self.room.library_code, "date": self.slot_date}
        expected = reverse("rooms:staff-schedule", query={
            "date": self.slot_date, "campus": "M", "category": "squad", "room": self.room.library_code,
        })
        response = self.client.get(self.slot_add_url, query)
        self.assertEqual(response.context["form"].initial["room"], self.room.pk)
        self.assertEqual(response.context["back_url"], expected)
        response = self.client.post(
            self.room_edit_url + f"?date={self.slot_date}",
            {"name": self.room.name, "location": "Updated library location"},
        )
        self.assertRedirects(response, expected)

    def test_slot_creation_rechecks_start_time_before_saving(self):
        start = timezone.localtime(self.slot.starts_at + timedelta(hours=1))
        data = {"room": self.room.pk, "starts_at": start.strftime("%Y-%m-%dT%H:%M")}

        with patch("rooms.views.timezone") as write_clock:
            write_clock.now.return_value = start
            response = self.client.post(self.slot_add_url, data)

        self.assertFalse(Slot.objects.filter(room=self.room, starts_at=start).exists())
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "starts_at", "Choose a start time in the future.")

    def test_staff_can_distinguish_same_named_rooms_when_adding_a_slot(self):
        other_room = Room.objects.create(name=self.room.name, location="Level 2", capacity=4, library_code="ML-09")
        response = self.client.get(self.slot_add_url)
        for room in (self.room, other_room):
            self.assertContains(
                response, f'<option value="{room.pk}">{room.display_name} · {room.location}</option>',
                html=True,
            )

        schedule = self.client.get(self.schedule_url, {"date": self.slot_date})
        for room in (self.room, other_room):
            schedule = self.client.get(self.schedule_url, {
                "date": self.slot_date, "category": room.library_type, "room": room.library_code,
            })
            self.assertContains(schedule, f'aria-label="Edit {room.display_name}, {room.location}"')

        start = timezone.localtime(self.slot.starts_at)
        data = {"room": other_room.pk, "starts_at": start.strftime("%Y-%m-%dT%H:%M")}
        response = self.client.post(self.slot_add_url, data, follow=True)
        self.assertContains(response, "Slot added.")
        self.assertTrue(Slot.objects.filter(room=other_room, starts_at=start).exists())

    def test_block_and_reopen_updates_both_student_availability_views_and_retains_history(self):
        other_slot = self.create_slot(self.slot.starts_at + timedelta(hours=1))
        Booking.objects.create(slot=other_slot, student=self.student)
        historical = Booking.objects.create(
            slot=self.slot, student=self.student, status=Booking.Status.RELEASED,
        )
        event = ReleaseEvent.objects.create(
            booking=historical, released_by=self.staff, reason="Fictional test history",
        )
        student = Client()
        student.force_login(self.student)
        filters = {"date": self.slot_date, "min_capacity": self.room.capacity}

        for action, availability, actions in (
            ("block", "Blocked", []), ("reopen", "Available", ["reserve"]),
        ):
            with self.subTest(action=action):
                response = self.client.post(self.slot_status_url, {"action": action}, follow=True)
                self.assertContains(
                    response, "Slot blocked." if action == "block" else "Slot reopened.",
                )
                browser = student.get(reverse("rooms:search"), filters)
                self.assertEqual(
                    next(slot.availability for slot in browser.context["slots"] if slot.pk == self.slot.pk),
                    availability,
                )
                self.assertNotContains(browser, self.room.library_code)
                results = student.get(reverse("availability-api"), filters).json()["slots"]
                result = next(slot for slot in results if slot["starts_at"] == timezone.localtime(self.slot.starts_at).isoformat())
                self.assertEqual(
                    (result["counts"][availability], result["eligible_actions"]),
                    (1, actions),
                )

        historical.refresh_from_db()
        self.assertEqual(historical.status, Booking.Status.RELEASED)
        self.assertEqual(historical.release_event.pk, event.pk)

    def test_overview_and_queue_use_selected_campus_and_room_log(self):
        pod = Room.objects.create(library_code="ML-01", name="Pod room", location="L1", capacity=2)
        sydney = Room.objects.create(library_code="SL-01", name="Sydney pod", location="L1", capacity=2)
        pod_slot = Slot.objects.create(room=pod, starts_at=self.slot.starts_at, ends_at=self.slot.ends_at)
        sydney_slot = Slot.objects.create(room=sydney, starts_at=self.slot.starts_at, ends_at=self.slot.ends_at)
        Booking.objects.create(slot=pod_slot, student=self.student, status=Booking.Status.CHECKED_IN)
        Booking.objects.create(slot=sydney_slot, student=self.student)
        no_show = Booking.objects.create(slot=self.slot, student=self.student)
        Booking.objects.create(slot=self.slot, student=self.student, status=Booking.Status.CANCELLED)
        self.create_slot(self.slot.starts_at + timedelta(hours=1), blocked=True)
        future = self.create_slot(self.slot.starts_at + timedelta(hours=2))
        Booking.objects.create(slot=future, student=self.student)
        clock = Value(self.slot.starts_at + timedelta(minutes=15), output_field=DateTimeField())
        params = {"date": self.slot_date, "campus": "M", "category": "squad", "room": self.room.library_code}
        with patch("rooms.views.Now", return_value=clock):
            response = self.client.get(self.schedule_url, params)
            sydney_response = self.client.get(self.schedule_url, {"date": self.slot_date, "campus": "S"})

        self.assertEqual(response.context["selected_room"], self.room)
        self.assertEqual(
            [response.context[key] for key in ("reserved_count", "checked_in_count", "blocked_count", "overdue_count")],
            [1, 1, 1, 1],
        )
        self.assertEqual([entry["slot"].pk for entry in response.context["overdue"]], [self.slot.pk])
        self.assertContains(response, f'{self.room.library_code} booking log')
        self.assertContains(response, "Cancelled booking")
        self.assertContains(response, "Current slot")
        self.assertContains(response, reverse("bookings:staff-release", args=[no_show.pk]))
        self.assertNotContains(response, sydney.library_code)
        self.assertNotContains(response, self.student.username)
        self.assertEqual(sydney_response.context["selected_room"], sydney)
        self.assertEqual(sydney_response.context["overdue_count"], 1)
        self.assertEqual(sydney_response.context["checked_in_count"], 0)

    def test_active_bookings_prevent_both_slot_actions(self):
        booking = Booking.objects.create(slot=self.slot, student=self.student)
        for status, blocked, action in (
            (Booking.Status.RESERVED, False, "block"),
            (Booking.Status.CHECKED_IN, True, "reopen"),
        ):
            with self.subTest(status=status):
                Slot.objects.filter(pk=self.slot.pk).update(is_blocked=blocked)
                Booking.objects.filter(pk=booking.pk).update(status=status)
                response = self.client.get(self.schedule_url, {"date": self.slot_date})
                self.assertNotContains(response, f'action="{self.slot_status_url}"')
                response = self.client.post(self.slot_status_url, {"action": action}, follow=True)
                self.assertContains(response, "Only future slots without an active booking")
                self.slot.refresh_from_db()
                booking.refresh_from_db()
                self.assertEqual(self.slot.is_blocked, blocked)
                self.assertEqual(booking.status, status)

    def test_slot_changes_are_rejected_at_and_after_start(self):
        for elapsed in (timedelta(0), timedelta(hours=2)):
            with self.subTest(elapsed=elapsed):
                clock = Value(self.slot.starts_at + elapsed, output_field=DateTimeField())
                with patch("rooms.views.Now", return_value=clock):
                    response = self.client.post(self.slot_status_url, {"action": "block"}, follow=True)
                self.assertContains(response, "Only future slots without an active booking")
                self.slot.refresh_from_db()
                self.assertFalse(self.slot.is_blocked)

    def test_staff_routes_enforce_roles_for_reads_and_writes(self):
        requests = (
            ("get", self.schedule_url), ("post", self.room_add_url),
            ("post", self.room_edit_url), ("post", self.slot_add_url),
            ("post", self.slot_status_url),
        )
        data = {"name": "Forbidden room", "location": "L2", "capacity": 8, "action": "block"}
        self.client.logout()
        for method, url in requests:
            response = getattr(self.client, method)(url, data if method == "post" else {})
            self.assertRedirects(response, f"{reverse('login')}?next={url}")
        for user in (self.student, self.mixed):
            self.client.force_login(user)
            for method, url in requests:
                with self.subTest(user=user.username, method=method, url=url):
                    response = getattr(self.client, method)(url, data)
                    self.assertEqual(response.status_code, 403)
        self.assertEqual(list(Room.objects.values_list("name", flat=True)), ["Study room"])
        self.slot.refresh_from_db()
        self.assertFalse(self.slot.is_blocked)

    def test_slot_status_requires_csrf_protected_post_and_valid_action(self):
        self.assertEqual(self.client.get(self.slot_status_url).status_code, 405)
        self.assertEqual(self.client.post(self.slot_status_url, {"action": "toggle"}).status_code, 400)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff)
        self.assertEqual(csrf_client.post(self.slot_status_url, {"action": "block"}).status_code, 403)
        self.slot.refresh_from_db()
        self.assertFalse(self.slot.is_blocked)
