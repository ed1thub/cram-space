from getpass import getpass

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from accounts.identity import create_account
from accounts.roles import MEMBER, STAFF


class Command(BaseCommand):

    help = "Create fictional Member and Staff accounts safely."

    def handle(self, *args, **options):

        collisions = []

        for email, role, first_name, last_name, address in [
            ("member_demo@cramspace.example", MEMBER, "Ana", "Reid", "12 Example Street, Melbourne VIC 3000"),
            ("member_demo_2@cramspace.example", MEMBER, "Ben", "Okafor", "34 Sample Road, Sydney NSW 2000"),
            ("member_demo_3@cramspace.example", MEMBER, "Chloe", "Tran", "56 Demo Lane, Melbourne VIC 3000"),
            ("staff_demo@cramspace.example", STAFF, "Sam", "Porter", "78 Placeholder Avenue, Sydney NSW 2000"),
        ]:

            user = User.objects.filter(email__iexact=email).first()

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
                            f"Skipped existing account: {email}, member number {user.username}"
                        )
                    )

                else:
                    collisions.append(email)

                    self.stderr.write(
                        self.style.WARNING(
                            f"Account collision: {email}. "
                            f"Expected role: {role}. "
                            f"Existing roles: "
                            f"{sorted(existing_roles)}. "
                            "Existing account left unchanged."
                        )
                    )

                continue

            password = getpass(
                f"Enter password for {email}: "
            )

            user = User(email=email, first_name=first_name, last_name=last_name)

            try:
                validate_password(password, user)
            except ValidationError as error:
                raise CommandError("; ".join(error.messages))

            user.set_password(password)
            create_account(user, role, address=address)

            self.stdout.write(
                self.style.SUCCESS(
                    f"Created account: {email}, member number {user.username}, role {role}"
                )
            )

        if collisions:
            raise CommandError(
                "Unexpected account collisions: "
                + ", ".join(collisions)
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Sample account setup completed safely."
            )
        )
