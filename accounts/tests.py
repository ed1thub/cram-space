from django.test import TestCase
from django.contrib.auth.models import User, Group
from django.urls import reverse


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