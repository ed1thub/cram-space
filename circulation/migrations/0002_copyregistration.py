import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("circulation", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="CopyRegistration",
            fields=[
                ("token", models.UUIDField(editable=False, primary_key=True, serialize=False)),
                ("campus", models.CharField(choices=[("M", "Melbourne"), ("S", "Sydney")], max_length=1)),
                ("location", models.CharField(max_length=150)),
                ("quantity", models.PositiveSmallIntegerField()),
                ("staff", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("title", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="circulation.booktitle")),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=models.Q(campus__in={"M": "Melbourne", "S": "Sydney"}), name="registration_valid_campus"),
                models.CheckConstraint(condition=models.Q(quantity__range=(1, 1000)), name="registration_valid_quantity"),
            ]},
        ),
    ]
