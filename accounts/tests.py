from django.test import TestCase
from django.contrib.auth import authenticate
from django.contrib.auth.models import User, Group
from django.urls import reverse
from django.utils.html import escape
from io import StringIO
from unittest.mock import patch
from urllib.parse import quote, urlencode

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError

from .models import MemberProfile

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

    def test_student_workspace_uses_one_sidebar_destination_and_three_record_tabs(self):
        self.client.force_login(self.student)
        overview = self.client.get(reverse("member_dashboard"))
        self.assertContains(overview, "My workspace", count=1)
        self.assertNotContains(overview, f'href="{reverse("circulation:my-library")}"')
        self.assertContains(overview, 'data-slot="sidebar-menu-button"')
        tabs = ("bookings:history", "circulation:my-library", "shop:my-orders")
        for page in tabs:
            with self.subTest(page=page):
                response = self.client.get(reverse(page))
                self.assertContains(response, '<h1>My workspace</h1>', html=True)
                self.assertContains(response, 'data-slot="tabs-trigger"', count=3)
                self.assertContains(response, f'href="{reverse(page)}" aria-current="page"')
                for url in tabs:
                    self.assertContains(response, f'href="{reverse(url)}"')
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

class MembershipTests(TestCase):
    password = "Quiet!Shelf482"

    def setUp(self):
        self.member = self.make_member(username="48201937", email="ana@example.com",
                                       first_name="Ana", last_name="Silva")

    def make_member(self, role="Member", **fields):
        user = User.objects.create_user(password=self.password, **fields)
        user.groups.add(Group.objects.get_or_create(name=role)[0])
        return user

    def details(self, **changes):
        return {"first_name": "Mei", "last_name": "Chen", "email": "Mei.Chen@Example.com",
                "address": "1 Example Street, Melbourne VIC 3000", "phone": "",
                "password1": self.password, "password2": self.password, **changes}

    def profile(self, **changes):
        return {"email": "ana@example.com", "address": "2 New Street", "phone": "", "current_password": "", **changes}

    def log_in(self, value, password=None):
        return self.client.post(reverse("login"), {"username": value, "password": password or self.password})

    def test_sign_up_creates_member_and_shows_number(self):
        staff_group = Group.objects.create(name="Staff")
        self.assertContains(self.client.get(reverse("login")), f'href="{reverse("signup")}"')
        response = self.client.post(reverse("signup"), self.details(
            groups=staff_group.pk, is_staff="on", is_superuser="on", username="chosen_name"))

        self.assertRedirects(response, reverse("welcome"), fetch_redirect_response=False)
        user = User.objects.get(email="mei.chen@example.com")
        self.assertRegex(user.username, r"^[1-9][0-9]{7}$")
        self.assertEqual((user.first_name, user.last_name, user.profile.address, user.profile.phone),
                         ("Mei", "Chen", "1 Example Street, Melbourne VIC 3000", ""))
        self.assertEqual([group.name for group in user.groups.all()], ["Member"])
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertTrue(user.check_password(self.password))
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))
        welcome = self.client.get(response.url)
        self.assertContains(welcome, f"Your member number is {user.username}. Use it or your email to log in.")
        self.assertNotContains(welcome, self.member.username)
        self.assertIn("no-store", welcome.headers["Cache-Control"])
        self.assertRedirects(self.client.get(reverse("signup")), "/", fetch_redirect_response=False)

    def test_sign_up_required_fields(self):
        page = self.client.get(reverse("signup"))
        self.assertEqual(list(page.context["form"].fields),
                         ["first_name", "last_name", "email", "address", "phone", "password1", "password2"])
        self.assertContains(page, "We use this to contact you about borrowed books.")
        self.assertContains(page, "Phone number (optional)")
        self.assertContains(page, "Create free account")
        cases = [(name, {name: ""}) for name in
                 ("first_name", "last_name", "email", "address", "password1", "password2")]
        cases += [("email", {"email": "ANA@Example.com"}), ("phone", {"phone": "call me"}), ("phone", {"phone": "--------"}),
                  ("password2", {"password1": "mei.chen@example.com", "password2": "mei.chen@example.com"}),
                  ("password2", {"first_name": "Bartholomew", "password1": "Bartholomew1", "password2": "Bartholomew1"}),
                  ("password2", {"password2": "Different!Shelf482"}),
                  ("password2", {"password1": "password123", "password2": "password123"})]
        for field, change in cases:
            with self.subTest(change=change):
                response = self.client.post(reverse("signup"), self.details(**change))
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_sign_up_email_taken_after_validation_is_a_field_error(self):
        with patch("accounts.forms.SignUpForm.clean_email", lambda form: form.cleaned_data["email"].lower()):
            response = self.client.post(reverse("signup"), self.details(email="ana@example.com"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_other_database_conflicts_are_not_reported_as_a_used_email(self):
        with patch("accounts.views.create_account", side_effect=IntegrityError("other")):
            with self.assertRaisesMessage(IntegrityError, "other"):
                self.client.post(reverse("signup"), self.details())
        self.client.force_login(self.member)
        with patch("accounts.forms.ProfileForm.save", side_effect=IntegrityError("other")):
            with self.assertRaisesMessage(IntegrityError, "other"):
                self.client.post(reverse("account"), self.profile())

    def test_email_case_is_ignored_outside_ascii(self):
        self.client.post(reverse("signup"), self.details(email="mei@BÜCHER.example"))
        self.client.logout()
        self.assertRedirects(self.log_in("MEI@BÜCHER.EXAMPLE"), "/", fetch_redirect_response=False)

    def test_international_email_has_one_owner_in_sign_up_profile_and_login(self):
        owner = self.make_member(username="59312048", email="legacy@M\u00dcNICH.example")
        for typed in ("legacy@m\u00fcnich.example", "legacy@M\u00dcNICH.example", "legacy@xn--mnich-kva.example"):
            with self.subTest(typed=typed):
                response = self.client.post(reverse("signup"), self.details(email=typed))
                self.assertEqual(list(response.context["form"].errors), ["email"])
                self.client.force_login(self.member)
                response = self.client.post(reverse("account"), self.profile(email=typed, current_password=self.password))
                self.assertEqual(list(response.context["form"].errors), ["email"])
                self.client.logout()
                self.client.post(reverse("login"), {"username": typed, "password": self.password})
                self.assertEqual(self.client.session["_auth_user_id"], str(owner.pk))
                self.client.logout()

    def test_login_accepts_number_or_email(self):
        self.assertContains(self.client.get(reverse("login")), "Member number or email")
        for value in ("48201937", "4820 1937", "ana@example.com", "ANA@EXAMPLE.COM"):
            with self.subTest(value=value):
                self.client.logout()
                self.assertRedirects(self.log_in(value), "/", fetch_redirect_response=False)
                self.assertEqual(self.client.session["_auth_user_id"], str(self.member.pk))
        self.assertEqual(authenticate(username="4820 1937", password=self.password), self.member)
        self.assertIsNone(authenticate(username=None, password=self.password))
        self.assertIsNone(authenticate(username="48201937", password=None))

    def test_login_failures_look_the_same(self):
        self.make_member(username="59312048", email="gone@example.com", is_active=False)
        errors = []
        for value, password in (("nobody@example.com", None), ("48201937", "wrong-password"), ("gone@example.com", None)):
            with self.subTest(value=value):
                response = self.log_in(value, password)
                self.assertNotIn("_auth_user_id", self.client.session)
                errors.append(list(response.context["form"].non_field_errors()))
        self.assertEqual(errors[0], errors[1])
        self.assertEqual(errors[0], errors[2])
        self.assertIn("member number or email", errors[0][0])

    def test_welcome_keeps_safe_next_only(self):
        checkout = "/shop/items/1/checkout/?quantity=2&campus=M"
        query = "?" + urlencode({"next": checkout})
        page = self.client.get(reverse("signup") + query)
        self.assertContains(page, f'href="{reverse("login")}?next={quote(checkout)}"')
        failed = self.client.post(reverse("signup"), self.details(first_name="", next=checkout))
        self.assertContains(failed, f'name="next" value="{escape(checkout)}"')
        response = self.client.post(reverse("signup"), self.details(next=checkout))
        self.assertRedirects(response, reverse("welcome") + query, fetch_redirect_response=False)
        self.assertContains(self.client.get(response.url), f'href="{escape(checkout)}"')
        for next_url, kept in (("/shop/", "/shop/"), ("https://example.com/", "/"), ("//example.com/", "/")):
            with self.subTest(next_url=next_url):
                page = self.client.get(reverse("welcome"), {"next": next_url})
                self.assertContains(page, f'<a class="btn" href="{kept}">Continue</a>', html=True)
        self.client.logout()
        response = self.client.post(reverse("signup"), self.details(email="b@example.com", next="https://example.com/"))
        self.assertRedirects(response, reverse("welcome"), fetch_redirect_response=False)

    def test_account_page_edits_only_own_details(self):
        other = self.make_member(username="59312048", email="o@example.com", first_name="O", last_name="Ther")
        MemberProfile.objects.create(user=other, address="Other address")
        self.client.force_login(self.member)
        url = reverse("account")
        page = self.client.get(url)
        for text in ("48201937", "Ana Silva", "ana@example.com", f'href="{url}"'):
            self.assertContains(page, text)
        self.assertEqual(list(page.context["form"].fields), ["email", "address", "phone", "current_password"])
        self.assertIn("no-store", page.headers["Cache-Control"])
        self.assertFalse(MemberProfile.objects.filter(user=self.member).exists())

        posted = {"address": "2 New Street", "phone": "0400 000 000", "user": other.pk,
                  "first_name": "Changed", "last_name": "Name", "email": "ana@example.com", "username": "11111111"}
        self.assertRedirects(self.client.post(url, posted), url, fetch_redirect_response=False)
        self.member.refresh_from_db()
        self.assertEqual((self.member.profile.address, self.member.profile.phone), ("2 New Street", "0400 000 000"))
        self.assertEqual((self.member.username, self.member.first_name, self.member.last_name, self.member.email),
                         ("48201937", "Ana", "Silva", "ana@example.com"))
        self.assertEqual(MemberProfile.objects.get(user=other).address, "Other address")
        self.assertContains(self.client.get(url), "Your details were saved.")

        response = self.client.post(url, self.profile(address="", phone="nope"))
        self.assertEqual(set(response.context["form"].errors), {"address", "phone"})
        self.assertEqual(MemberProfile.objects.get(user=self.member).address, "2 New Street")

    def test_changing_email_needs_the_password_and_a_free_address(self):
        self.make_member(username="59312048", email="o@example.com")
        self.client.force_login(self.member)
        url = reverse("account")
        for change, field in (({"email": "new@example.com"}, "current_password"),
                              ({"email": "new@example.com", "current_password": "wrong"}, "current_password"),
                              ({"email": "O@Example.com", "current_password": self.password}, "email"),
                              ({"email": ""}, "email")):
            with self.subTest(change=change):
                response = self.client.post(url, self.profile(**change))
                self.assertEqual(list(response.context["form"].errors), [field])
                self.assertNotContains(response, self.password)
                self.member.refresh_from_db()
                self.assertEqual(self.member.email, "ana@example.com")
        self.assertFalse(MemberProfile.objects.filter(user=self.member).exists())
        with patch("accounts.forms.ProfileForm.clean_email", lambda form: form.cleaned_data["email"]):
            response = self.client.post(url, self.profile(email="o@example.com", current_password=self.password))
        self.assertEqual(list(response.context["form"].errors), ["email"])

        data = self.profile(email="New@Example.com", current_password=self.password)
        self.assertRedirects(self.client.post(url, data), url)
        self.client.logout()
        self.log_in("ana@example.com")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.log_in("new@example.com"), "/", fetch_redirect_response=False)

    def test_account_page_asks_for_a_missing_name_once(self):
        User.objects.filter(pk=self.member.pk).update(last_name="")
        self.client.force_login(self.member)
        url = reverse("account")
        self.assertEqual(list(self.client.get(url).context["form"].fields),
                         ["first_name", "last_name", "email", "address", "phone", "current_password"])
        response = self.client.post(url, self.profile(first_name="", last_name=""))
        self.assertEqual(set(response.context["form"].errors), {"first_name", "last_name"})
        self.client.post(url, self.profile(first_name="Ana", last_name="Lima"))
        self.client.post(url, self.profile(first_name="Changed", last_name="Again"))
        self.member.refresh_from_db()
        self.assertEqual(self.member.get_full_name(), "Ana Lima")
        self.assertNotIn("first_name", self.client.get(url).context["form"].fields)

    def test_dashboard_asks_for_a_missing_name(self):
        self.client.force_login(self.member)
        url = reverse("member_dashboard")
        self.assertNotContains(self.client.get(url), "Add your name")
        for blank in ({"first_name": ""}, {"last_name": ""}):
            with self.subTest(blank=blank):
                User.objects.filter(pk=self.member.pk).update(**{"first_name": "Ana", "last_name": "Silva", **blank})
                page = self.client.get(url)
                self.assertContains(page, f'Add your name in <a href="{reverse("account")}">My account</a>')
                self.assertContains(page, "Staff match it to your photo ID.")

    def test_sign_up_form_disables_its_button_once_sent(self):
        self.assertContains(self.client.get(reverse("signup")), "data-submit-once")
        self.assertContains(self.client.get(reverse("signup")), "submit-once.js")
        self.assertNotContains(self.client.get(reverse("login")), "data-submit-once")

    def test_account_menu_and_member_only_pages(self):
        for name in ("welcome", "account"):
            self.assertRedirects(self.client.get(reverse(name)), f"{reverse('login')}?next={reverse(name)}",
                                 fetch_redirect_response=False)
        self.client.force_login(self.member)
        menu = self.client.get(reverse("account"))
        self.assertContains(menu, 'aria-label="Account menu for Ana Silva"')
        self.assertContains(menu, "My account")
        User.objects.filter(pk=self.member.pk).update(first_name="", last_name="")
        self.assertContains(self.client.get(reverse("account")), 'aria-label="Account menu for 48201937"')

        self.client.force_login(self.make_member(role="Staff", username="59312048", first_name="Sam", last_name="Lee"))
        for name in ("welcome", "account"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        page = self.client.get(reverse("staff_dashboard"))
        self.assertContains(page, "Sam Lee")
        self.assertContains(page, "59312048")
        self.assertNotContains(page, "My account")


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


class HomeTests(TestCase):
    def test_home_is_public(self):
        response = self.client.get(reverse("home"))
        self.assertContains(
            response, "A not-for-profit library. Book sales help fund free reading, study rooms and lending.",
        )
        self.assertContains(response, "Melbourne")
        self.assertContains(response, "Sydney")
        # The header links to these pages too, so look only at the page itself.
        main = response.content.decode().split("<main", 1)[1]
        for name in ("circulation:catalogue", "shop:list", "signup"):
            self.assertIn(f'href="{reverse(name)}"', main)
        for role, dashboard in (("Member", "member_dashboard"), ("Staff", "staff_dashboard")):
            user = User.objects.create_user(username=f"home_{role}")
            user.groups.add(Group.objects.create(name=role))
            self.client.force_login(user)
            self.assertRedirects(self.client.get(reverse("home")), reverse(dashboard), fetch_redirect_response=False)
