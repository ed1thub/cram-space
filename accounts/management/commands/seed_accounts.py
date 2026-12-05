from getpass import getpass

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User, Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction


class Command(BaseCommand):

    help = "Create fictional Student and Staff accounts safely."

    def handle(self, *args, **options):

        collisions = []

        for username, role in [
            ("student_demo", "Student"),
            ("student_demo_2", "Student"),
            ("student_demo_3", "Student"),
            ("staff_demo", "Staff"),
        ]:

            user = User.objects.filter(username=username).first()

            if user is not None:
                existing_roles = set(
                    user.groups.values_list("name", flat=True)
                )

                if (
                    existing_roles == {role}
                    and not user.is_staff
                    and not user.is_superuser
                    and user.is_active
                ):
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Skipped existing account: {username}"
                        )
                    )

                else:
                    collisions.append(username)

                    self.stderr.write(
                        self.style.WARNING(
                            f"Username collision: {username}. "
                            f"Expected role: {role}. "
                            f"Existing roles: "
                            f"{sorted(existing_roles)}. "
                            "Existing account left unchanged."
                        )
                    )

                continue

            password = getpass(
                f"Enter password for {username}: "
            )

            user = User(username=username)

            try:
                validate_password(password, user)
            except ValidationError as error:
                raise CommandError("; ".join(error.messages))

            with transaction.atomic():
                group, _ = Group.objects.get_or_create(name=role)

                user.set_password(password)
                user.save()
                user.groups.add(group)

            self.stdout.write(
                self.style.SUCCESS(
                    f"Created user: {username} with role {role}"
                )
            )

        if collisions:
            raise CommandError(
                "Unexpected username collisions: "
                + ", ".join(collisions)
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Sample account setup completed safely."
            )
        )
