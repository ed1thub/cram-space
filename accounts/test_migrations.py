from datetime import datetime, timedelta, timezone
from uuid import uuid4

from django.contrib.auth import authenticate
from django.contrib.auth.models import Group, User
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from bookings.models import Booking
from circulation.models import BookCopy, BookLoan, BookTitle
from rooms.models import Room, Slot


BEFORE = [("accounts", None)]
AFTER = [("accounts", "0001_rename_student_role")]


class RenameStudentRoleTests(TransactionTestCase):
    def setUp(self):
        leaves = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, leaves)
        self.migrate(BEFORE)
        apps = MigrationExecutor(connection).loader.project_state(
            [("auth", "0012_alter_user_first_name_max_length")]
        ).apps
        self.Group = apps.get_model("auth", "Group")
        self.User = apps.get_model("auth", "User")

    def migrate(self, targets):
        MigrationExecutor(connection).migrate(targets)

    def group_names(self, user):
        return [group.name for group in user.groups.all()]

    def test_student_group_becomes_member_and_keeps_its_users(self):
        user = self.User.objects.create(username="reader")
        user.groups.add(self.Group.objects.create(name="Student"))

        self.migrate(AFTER)

        self.assertEqual(self.group_names(user), ["Member"])
        self.migrate(BEFORE)
        self.assertEqual(self.group_names(user), ["Student"])

    def test_users_move_into_an_existing_member_group(self):
        student = self.User.objects.create(username="old")
        both = self.User.objects.create(username="both")
        old_group = self.Group.objects.create(name="Student")
        new_group = self.Group.objects.create(name="Member")
        student.groups.add(old_group)
        both.groups.add(old_group, new_group)

        self.migrate(AFTER)

        self.assertEqual(self.group_names(student), ["Member"])
        self.assertEqual(self.group_names(both), ["Member"])
        self.assertFalse(self.Group.objects.filter(name="Student").exists())

    def test_no_group_is_created_on_an_empty_database(self):
        self.migrate(AFTER)

        self.assertFalse(self.Group.objects.exists())


class MemberNumberMigrationTests(TransactionTestCase):
    def setUp(self):
        leaves = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, leaves)
        self.migrate(AFTER)

    def migrate(self, targets):
        MigrationExecutor(connection).migrate(targets)

    def upgrade(self):
        self.migrate([("accounts", "0003_member_numbers")])

    def test_existing_accounts_get_number_and_email(self):
        student = User.objects.create_user("student_demo", password="FictionalTest!482")
        member = Group.objects.create(name="Member")
        student.groups.add(member)
        starts = datetime(2027, 1, 4, 0, tzinfo=timezone.utc)
        room = Room.objects.create(name="Pod 1", location="Melbourne", capacity=2)
        slot = Slot.objects.create(room=room, starts_at=starts, ends_at=starts + timedelta(hours=1))
        booking = Booking.objects.create(student=student, slot=slot)
        password = student.password

        self.upgrade()

        student.refresh_from_db()
        self.assertRegex(student.username, r"^[1-9][0-9]{7}$")
        self.assertEqual(student.email, "member_demo@cramspace.example")
        self.assertEqual(student.password, password)
        self.assertEqual(list(student.groups.all()), [member])
        self.assertEqual(list(Booking.objects.for_student(student)), [booking])

    def test_generated_emails_are_valid_and_unique(self):
        User.objects.create(username="taken", email="JO.bloggs@cramspace.example", is_superuser=True)
        clash = User.objects.create(username="jo@bloggs")
        odd = User.objects.create(username=".Zo\u00eb..@.")
        kept = User.objects.create(username="staff_demo")
        User.objects.filter(pk=kept.pk).update(email="Real@x.com")

        self.upgrade()

        for user in (clash, odd, kept):
            user.refresh_from_db()
            user.full_clean(exclude=["password"])
        self.assertEqual(clash.email, f"jo.bloggs-{clash.pk}@cramspace.example")
        self.assertEqual(odd.email, "zo-@cramspace.example")
        self.assertEqual(kept.email, "Real@x.com")

    def test_superusers_and_member_numbers_are_left_alone(self):
        root = User.objects.create(username="root", is_superuser=True)
        numbered = User.objects.create(username="48201937")

        self.upgrade()

        root.refresh_from_db()
        numbered.refresh_from_db()
        self.assertEqual((root.username, root.email), ("root", ""))
        self.assertEqual((numbered.username, numbered.email), ("48201937", ""))

    def test_reverse_drops_the_email_index(self):
        self.upgrade()
        self.migrate(AFTER)

        with transaction.atomic():
            User.objects.create(username="one", email="a@x.com")
            User.objects.create(username="two", email="A@x.com")
        self.assertEqual(User.objects.count(), 2)
        User.objects.filter(username="two").update(email="b@x.com")
        self.upgrade()
        with self.assertRaises(IntegrityError):
            User.objects.create(username="three", email="B@x.com")


class CanonicalEmailMigrationTests(TransactionTestCase):
    """0004 must bring databases already on 0003 to one stored form of each email."""

    def setUp(self):
        leaves = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(self.migrate, leaves)

    def migrate(self, targets):
        MigrationExecutor(connection).migrate(targets)

    def legacy(self, username, email, **fields):
        user = User.objects.create_user(username, password="FictionalTest!482", **fields)
        # update() stores the email exactly as an older version did.
        User.objects.filter(pk=user.pk).update(email=email)
        return user

    def test_legacy_international_email_logs_in_from_before_member_numbers(self):
        self.migrate(AFTER)
        user = self.legacy("student_demo", "legacy@M\u00dcNICH.example")
        member = Group.objects.create(name="Member")
        user.groups.add(member)
        starts = datetime(2027, 1, 4, 0, tzinfo=timezone.utc)
        room = Room.objects.create(name="Pod 1", location="Melbourne", capacity=2)
        slot = Slot.objects.create(room=room, starts_at=starts, ends_at=starts + timedelta(hours=1))
        booking = Booking.objects.create(student=user, slot=slot)
        title = BookTitle.objects.create(title="Legacy", author="A", subject="S", catalogue_code="LEG-1")
        copy = BookCopy.objects.create(title=title, campus="M", code="M-LEG", location="Shelf", status="on_loan")
        loan = BookLoan.objects.create(student=user, copy=copy, checked_out_at=starts,
                                       due_at=starts + timedelta(days=14), confirmation_token=uuid4())
        password = user.password

        self.migrate([("accounts", "0004_canonical_emails")])

        user.refresh_from_db()
        self.assertEqual((user.email, user.password), ("legacy@m\u00fcnich.example", password))
        self.assertEqual(list(user.groups.all()), [member])
        self.assertEqual((booking.student_id, loan.student_id), (user.pk, user.pk))
        self.assertEqual((Booking.objects.get().student_id, BookLoan.objects.get().student_id), (user.pk, user.pk))
        for typed in ("legacy@M\u00dcNICH.example", "LEGACY@m\u00fcnich.example",
                      "legacy@xn--mnich-kva.example", user.username):
            with self.subTest(typed=typed):
                self.assertEqual(authenticate(username=typed, password="FictionalTest!482"), user)
        connection.check_constraints()

    def test_collision_on_an_upgraded_database_saves_nothing_and_can_be_repaired(self):
        self.migrate([("accounts", "0003_member_numbers")])
        first = self.legacy("48201937", "legacy@M\u00dcNICH.example")
        second = self.legacy("59312048", "legacy@m\u00fcnich.example")
        other = self.legacy("60423159", "Other@X.com")

        with self.assertRaisesMessage(IntegrityError, f"{first.pk}, {second.pk}"):
            self.migrate([("accounts", "0004_canonical_emails")])

        emails = dict(User.objects.values_list("pk", "email"))
        self.assertEqual(emails, {first.pk: "legacy@M\u00dcNICH.example", second.pk: "legacy@m\u00fcnich.example",
                                  other.pk: "Other@X.com"})
        User.objects.filter(pk=second.pk).update(email="second@example.com")
        self.migrate([("accounts", "0004_canonical_emails")])
        self.assertEqual(set(User.objects.values_list("email", flat=True)),
                         {"legacy@m\u00fcnich.example", "second@example.com", "other@x.com"})

    def test_collision_before_member_numbers_keeps_old_usernames(self):
        self.migrate(AFTER)
        first = self.legacy("one", "legacy@M\u00dcNICH.example")
        second = self.legacy("two", "legacy@m\u00fcnich.example")

        with self.assertRaisesMessage(IntegrityError, f"{first.pk}, {second.pk}"):
            self.migrate([("accounts", "0004_canonical_emails")])

        self.assertEqual(set(User.objects.values_list("username", flat=True)), {"one", "two"})
        User.objects.filter(pk=second.pk).update(email="second@example.com")
        self.migrate([("accounts", "0004_canonical_emails")])
        self.assertFalse(User.objects.filter(username__in=("one", "two")).exists())

    def test_numbered_account_without_email_stays_blank(self):
        self.migrate(AFTER)
        user = self.legacy("48201937", "")
        password = user.password

        self.migrate([("accounts", "0004_canonical_emails")])

        user.refresh_from_db()
        self.assertEqual((user.username, user.email, user.password), ("48201937", "", password))
        self.assertEqual(authenticate(username="48201937", password="FictionalTest!482"), user)
