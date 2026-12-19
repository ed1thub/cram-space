from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bookings", "0002_booking_party_size")]

    operations = [
        migrations.AddField(
            model_name="booking",
            name="confirmation_token",
            field=models.UUIDField(blank=True, editable=False, null=True),
        ),
        migrations.AddConstraint(
            model_name="booking",
            constraint=models.UniqueConstraint(
                fields=("student", "confirmation_token"),
                name="unique_student_confirmation_token",
            ),
        ),
    ]
