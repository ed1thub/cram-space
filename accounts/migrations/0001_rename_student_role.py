from django.db import migrations


def rename_group(apps, schema_editor, old, new):
    groups = apps.get_model("auth", "Group").objects.using(schema_editor.connection.alias)
    source = groups.filter(name=old).first()
    if source is None:
        return
    target = groups.filter(name=new).first()
    if target is None:
        source.name = new
        source.save(update_fields=["name"])
    else:
        target.user_set.add(*source.user_set.all())
        source.delete()


def forwards(apps, schema_editor):
    rename_group(apps, schema_editor, "Student", "Member")


def backwards(apps, schema_editor):
    rename_group(apps, schema_editor, "Member", "Student")


class Migration(migrations.Migration):
    dependencies = [("auth", "0012_alter_user_first_name_max_length")]

    operations = [migrations.RunPython(forwards, backwards)]
