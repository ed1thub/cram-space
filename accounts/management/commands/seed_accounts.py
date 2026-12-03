from getpass import getpass

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User, Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


class Command(BaseCommand):

    help = "Create fictional Student and Staff accounts."

    def handle(self, *args, **options):

        for username, role in [
            ("student_demo", "Student"),
            ("staff_demo", "Staff"),
        ]:

            group, _ = Group.objects.get_or_create(name=role)

            user = User.objects.filter(username=username).first()

            if user is None:
                password = getpass(f"Enter password for {username}: ")

                user = User(username=username)

                try:
                    validate_password(password, user)
                except ValidationError as error:
                    raise CommandError("; ".join(error.messages))

                user.set_password(password)
                user.save()

                self.stdout.write(
                    self.style.SUCCESS(f"Created user: {username}")
                )

            else:
                self.stdout.write(f"User already exists: {username}")

            user.groups.add(group)

            self.stdout.write(
                self.style.SUCCESS(
                    f"{username} assigned to {role}"
                )
            )

        self.stdout.write(
            self.style.SUCCESS("Sample account setup completed.")
        )