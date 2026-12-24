from datetime import datetime, timedelta, timezone

from django.contrib.auth.models import Group, User
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from bookings.models import Booking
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
        kept = User.objects.create(username="staff_demo", email="Real@x.com")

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
