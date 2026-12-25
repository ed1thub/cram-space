from django.db import migrations

from accounts.emails import canonical_changes


def store_canonical_emails(apps, schema_editor):
    users = apps.get_model("auth", "User").objects.using(schema_editor.connection.alias)
    for pk, email in canonical_changes(users).items():
        users.filter(pk=pk).update(email=email)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_member_numbers")]

    # The earlier spelling is not kept, so reversing leaves emails as they are.
    operations = [migrations.RunPython(store_canonical_emails, migrations.RunPython.noop)]
