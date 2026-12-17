from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bookings", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="booking",
            name="party_size",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddConstraint(
            model_name="booking",
            constraint=models.CheckConstraint(
                condition=models.Q(party_size__isnull=True) | models.Q(party_size__gte=1, party_size__lte=6),
                name="booking_party_size_between_1_and_6",
            ),
        ),
    ]
