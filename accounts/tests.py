from django.test import TestCase
from django.contrib.auth.models import User, Group
from django.urls import reverse
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError

class AuthenticationTests(TestCase):

    def setUp(self):
        self.student_group = Group.objects.create(name="Member")
        self.staff_group = Group.objects.create(name="Staff")

        self.password = "LocalTestPassword!123"

        self.student = User.objects.create_user(
            username="test_student",
            password=self.password,
        )

        self.staff = User.objects.create_user(
            username="test_staff",
            password=self.password,
        )

        self.student.groups.add(self.student_group)
        self.staff.groups.add(self.staff_group)

    def test_login_page_loads(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/static/timefinder/room-types/max.webp")

    def test_sign_up_creates_a_signed_in_student_only(self):
        details = {"username": "new_reader", "password1": "Quiet!Shelf482", "password2": "Quiet!Shelf482",
                   "groups": self.staff_group.pk, "is_staff": "on", "is_superuser": "on"}
        self.assertContains(self.client.get(reverse("login")), f'href="{reverse("signup")}"')
        response = self.client.post(reverse("signup"), details)

        self.assertRedirects(response, "/", fetch_redirect_response=False)
        user = User.objects.get(username="new_reader")
        self.assertEqual([group.name for group in user.groups.all()], ["Member"])
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))
        self.assertRedirects(self.client.get(reverse("signup")), "/", fetch_redirect_response=False)

    def test_sign_up_rejects_bad_details_and_outside_redirects(self):
        good = {"username": "new_reader", "password1": "Quiet!Shelf482", "password2": "Quiet!Shelf482"}
        for change in ({"username": "TEST_student"}, {"password2": "different"}, {"password1": "12345678", "password2": "12345678"}):
            with self.subTest(change=change):
                response = self.client.post(reverse("signup"), {**good, **change})
                self.assertContains(response, "errorlist")
        self.assertFalse(User.objects.filter(username="new_reader").exists())
        response = self.client.post(reverse("signup"), {**good, "next": "https://example.com/"})
        self.assertRedirects(response, "/", fetch_redirect_response=False)

    def test_member_dashboard_showcases_room_types(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("member_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        for room_type, capacity in (("pod", "1–2 people"), ("squad", "3–4 people"), ("max", "3–6 people")):
            with self.subTest(room_type=room_type):
                self.assertContains(response, f'data-room-type="{room_type}"', count=1)
                self.assertContains(response, capacity)
        self.assertContains(response, "/static/timefinder/room-types/pod.webp")
        self.assertContains(response, "all seven Pods are booked for the selected library and time.")
        self.assertContains(response, f'href="{reverse("rooms:search")}"')
        self.assertContains(response, f'href="{reverse("bookings:history")}"')
        self.assertNotContains(response, "ML-01")
        self.assertNotContains(response, "SL-01")

    def test_student_workspace_uses_one_sidebar_destination_and_two_record_tabs(self):
        self.client.force_login(self.student)
        overview = self.client.get(reverse("member_dashboard"))
        self.assertContains(overview, "My workspace", count=1)
        self.assertNotContains(overview, f'href="{reverse("circulation:my-library")}"')
        self.assertContains(overview, 'data-slot="sidebar-menu-button"')
        for page, other_url in (
            ("bookings:history", "circulation:my-library"),
            ("circulation:my-library", "bookings:history"),
        ):
            with self.subTest(page=page):
                response = self.client.get(reverse(page))
                self.assertContains(response, '<h1>My workspace</h1>', html=True)
                self.assertContains(response, 'data-slot="tabs-trigger"', count=2)
                self.assertContains(response, f'href="{reverse(page)}" aria-current="page"')
                self.assertContains(response, f'href="{reverse(other_url)}"')
                self.assertContains(response, 'aria-label="My workspace sections"')
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_student_login(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "test_student",
                "password": self.password,
            },
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse("member_dashboard"),
        )
        self.assertIn("no-store", response.headers.get("Cache-Control", ""))

    def test_staff_login(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "test_staff",
                "password": self.password,
            },
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse("staff_dashboard"),
        )
        self.assertIn("no-store", response.headers.get("Cache-Control", ""))

    def test_invalid_credentials(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "test_student",
                "password": "incorrect-password",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_student_cannot_access_staff_dashboard(self):
        self.client.force_login(self.student)

        response = self.client.get(
            reverse("staff_dashboard")
        )

        self.assertEqual(response.status_code, 403)

    def test_staff_cannot_access_member_dashboard(self):
        self.client.force_login(self.staff)

        response = self.client.get(
            reverse("member_dashboard")
        )

        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_access(self):
        response = self.client.get(
            reverse("staff_dashboard")
        )

        self.assertRedirects(
            response,
            reverse("login") + "?next=" +
            reverse("staff_dashboard"),
        )

    def test_logout(self):
        self.client.force_login(self.student)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

        response = self.client.get(
            reverse("member_dashboard")
        )

        self.assertRedirects(
            response,
            reverse("login") + "?next=" +
            reverse("member_dashboard"),
        )

class SeedAccountsTests(TestCase):

    @patch(
        "accounts.management.commands.seed_accounts.getpass"
    )
    def test_fresh_database_and_safe_rerun(self, mock_getpass):
        mock_getpass.return_value = "FictionalTest!482"
        expected_roles = {
            "member_demo@cramspace.example": "Member",
            "member_demo_2@cramspace.example": "Member",
            "member_demo_3@cramspace.example": "Member",
            "staff_demo@cramspace.example": "Staff",
        }

        first_output = StringIO()
        call_command("seed_accounts", stdout=first_output)
        accounts = {account.email: account for account in User.objects.all()}
        self.assertCountEqual(accounts, expected_roles)
        initial = {email: (account.username, account.password) for email, account in accounts.items()}

        second_output = StringIO()
        call_command("seed_accounts", stdout=second_output)
        accounts = {account.email: account for account in User.objects.all()}

        self.assertCountEqual(accounts, expected_roles)
        self.assertEqual(mock_getpass.call_count, len(expected_roles))
        for email, role in expected_roles.items():
            with self.subTest(email=email):
                account = accounts[email]
                self.assertRegex(account.username, r"^[1-9][0-9]{7}$")
                self.assertEqual((account.username, account.password), initial[email])
                self.assertTrue(account.first_name and account.last_name and account.profile.address)
                self.assertCountEqual(account.groups.values_list("name", flat=True), [role])
                self.assertFalse(account.is_staff)
                self.assertFalse(account.is_superuser)
                for output in (first_output, second_output):
                    self.assertIn(f"{email}, member number {account.username}", output.getvalue())

    @patch(
        "accounts.management.commands.seed_accounts.getpass"
    )
    def test_unexpected_username_collision(self, mock_getpass):

        student_group = Group.objects.create(name="Member")
        staff_group = Group.objects.create(name="Staff")

        existing_user = User.objects.create_user(
            username="staff_demo",
            email="Staff_Demo@cramspace.example",
            password="FictionalTest!482",
        )

        existing_user.groups.add(student_group)

        for username in ("member_demo", "member_demo_2", "member_demo_3"):
            student = User.objects.create_user(username=username, email=f"{username}@cramspace.example", password="FictionalTest!739")
            student.groups.add(student_group)

        original_password = existing_user.password
        original_roles = set(
            existing_user.groups.values_list("name", flat=True)
        )

        error_output = StringIO()

        with self.assertRaises(CommandError):
            call_command(
                "seed_accounts",
                stdout=StringIO(),
                stderr=error_output,
            )

        existing_user.refresh_from_db()

        self.assertEqual(
            existing_user.password,
            original_password,
        )

        self.assertEqual(
            set(existing_user.groups.values_list("name", flat=True)),
            original_roles,
        )

        self.assertFalse(
            existing_user.groups.filter(pk=staff_group.pk).exists()
        )

        self.assertIn(
            "Account collision: staff_demo@cramspace.example",
            error_output.getvalue(),
        )

        self.assertEqual(User.objects.count(), 4)
        mock_getpass.assert_not_called()

    @patch(
        "accounts.management.commands.seed_accounts.getpass"
    )
    def test_additional_collision_cases(self, mock_getpass):

        student_group = Group.objects.create(name="Member")
        staff_group = Group.objects.create(name="Staff")

        for username in ("member_demo", "member_demo_2", "member_demo_3"):
            student = User.objects.create_user(username=username, email=f"{username}@cramspace.example", password="FictionalTest!482")
            student.groups.add(student_group)

        user = User.objects.create_user(
            username="staff_demo",
            email="Staff_Demo@cramspace.example",
            password="FictionalTest!739",
        )

        cases = [
            ("multiple_roles", [student_group, staff_group], {}),
            ("no_role", [], {}),
            ("admin_account", [staff_group], {"is_staff": True}),
            ("superuser", [staff_group], {"is_superuser": True}),
            ("inactive_account", [staff_group], {"is_active": False}),
        ]

        for label, groups, flags in cases:
            with self.subTest(case=label):

                user.is_staff = flags.get("is_staff", False)
                user.is_superuser = flags.get("is_superuser", False)
                user.is_active = flags.get("is_active", True)

                user.save()
                user.groups.set(groups)

                original_password = user.password
                original_roles = set(
                    user.groups.values_list("name", flat=True)
                )

                error_output = StringIO()

                with self.assertRaises(CommandError):
                    call_command(
                        "seed_accounts",
                        stdout=StringIO(),
                        stderr=error_output,
                    )

                user.refresh_from_db()

                self.assertEqual(user.password, original_password)

                self.assertEqual(
                    set(user.groups.values_list("name", flat=True)),
                    original_roles,
                )

                self.assertEqual(
                    user.is_staff,
                    flags.get("is_staff", False),
                )

                self.assertEqual(
                    user.is_superuser,
                    flags.get("is_superuser", False),
                )

                self.assertEqual(
                    user.is_active,
                    flags.get("is_active", True),
                )

                self.assertIn(
                    "Account collision: staff_demo@cramspace.example",
                    error_output.getvalue(),
                )

                self.assertEqual(User.objects.count(), 4)

        mock_getpass.assert_not_called()
