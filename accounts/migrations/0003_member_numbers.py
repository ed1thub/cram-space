import re
import secrets

from django.db import migrations

from accounts.emails import canonical_changes


def demo_email(users, user):
    local = user.username.lower().replace("student", "member").replace("@", ".")
    # Usernames allow letters and dots that an email address does not.
    local = re.sub(r"[^a-z0-9.+_-]", "-", local)
    local = re.sub(r"\.+", ".", local)[:40].strip(".") or "member"
    email = f"{local}@cramspace.example"
    while users.filter(email__iexact=email).exists():
        local = f"{local}-{user.pk}"
        email = f"{local}@cramspace.example"
    return email


def number_accounts(apps, schema_editor):
    users = apps.get_model("auth", "User").objects.using(schema_editor.connection.alias)
    # Old usernames are lost below, so stop first if 0004 could not finish.
    canonical_changes(users)
    for user in list(users.filter(is_superuser=False).order_by("pk")):
        if re.fullmatch(r"[1-9][0-9]{7}", user.username):
            continue
        if not user.email:
            user.email = demo_email(users, user)
        number = None
        while number is None or users.filter(username=number).exists():
            number = str(secrets.randbelow(90_000_000) + 10_000_000)
        user.username = number
        user.save(update_fields=["username", "email"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_memberprofile"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        # Old usernames are gone once converted, so reversing leaves accounts as they are.
        migrations.RunPython(number_accounts, migrations.RunPython.noop),
        # SQLite table rebuilds recreate only indexes Django knows, so a future migration
        # that alters auth_user must recreate this index.
        migrations.RunSQL(
            "CREATE UNIQUE INDEX accounts_user_email_ci ON auth_user (LOWER(email)) WHERE email <> ''",
            "DROP INDEX accounts_user_email_ci",
        ),
    ]
