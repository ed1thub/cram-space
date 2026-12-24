from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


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
