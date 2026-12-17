from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("rooms", "0002_enforce_hourly_slots"),
    ]

    operations = [
        migrations.AddField(
            model_name="room",
            name="library_code",
            field=models.CharField(blank=True, max_length=5, null=True, unique=True),
        ),
    ]
