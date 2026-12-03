from django.test import TestCase
from django.contrib.auth.models import User, Group
from django.urls import reverse
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError

class AuthenticationTests(TestCase):

    def setUp(self):
        self.student_group = Group.objects.create(name="Student")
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
            reverse("student_dashboard"),
        )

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

    def test_staff_cannot_access_student_dashboard(self):
        self.client.force_login(self.staff)

        response = self.client.get(
            reverse("student_dashboard")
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
            reverse("student_dashboard")
        )

        self.assertRedirects(
            response,
            reverse("login") + "?next=" +
            reverse("student_dashboard"),
        )

class SeedAccountsTests(TestCase):

    @patch(
        "accounts.management.commands.seed_accounts.getpass"
    )
    def test_fresh_database_and_safe_rerun(self, mock_getpass):
        mock_getpass.side_effect = [
            "FictionalTest!482",
            "FictionalTest!739",
        ]

        self.assertEqual(User.objects.count(), 0)

        call_command("seed_accounts", stdout=StringIO())

        student = User.objects.get(username="student_demo")
        staff = User.objects.get(username="staff_demo")

        self.assertEqual(User.objects.count(), 2)

        self.assertEqual(
            set(student.groups.values_list("name", flat=True)),
            {"Student"},
        )

        self.assertEqual(
            set(staff.groups.values_list("name", flat=True)),
            {"Staff"},
        )

        student_password = student.password
        staff_password = staff.password

        # Run the command a second time.
        call_command("seed_accounts", stdout=StringIO())

        student.refresh_from_db()
        staff.refresh_from_db()

        self.assertEqual(User.objects.count(), 2)
        self.assertEqual(mock_getpass.call_count, 2)

        self.assertEqual(student.password, student_password)
        self.assertEqual(staff.password, staff_password)

        self.assertEqual(
            set(student.groups.values_list("name", flat=True)),
            {"Student"},
        )

        self.assertEqual(
            set(staff.groups.values_list("name", flat=True)),
            {"Staff"},
        )

    @patch(
        "accounts.management.commands.seed_accounts.getpass"
    )
    def test_unexpected_username_collision(self, mock_getpass):

        student_group = Group.objects.create(name="Student")
        staff_group = Group.objects.create(name="Staff")

        existing_user = User.objects.create_user(
            username="staff_demo",
            password="FictionalTest!482",
        )

        existing_user.groups.add(student_group)

        student = User.objects.create_user(
            username="student_demo",
            password="FictionalTest!739",
        )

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
            "Username collision: staff_demo",
            error_output.getvalue(),
        )

        self.assertEqual(User.objects.count(), 2)
        mock_getpass.assert_not_called()

    @patch(
        "accounts.management.commands.seed_accounts.getpass"
    )
    def test_additional_collision_cases(self, mock_getpass):

        student_group = Group.objects.create(name="Student")
        staff_group = Group.objects.create(name="Staff")

        student = User.objects.create_user(
            username="student_demo",
            password="FictionalTest!482",
        )
        student.groups.add(student_group)

        user = User.objects.create_user(
            username="staff_demo",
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
                    "Username collision: staff_demo",
                    error_output.getvalue(),
                )

                self.assertEqual(User.objects.count(), 2)

        mock_getpass.assert_not_called()