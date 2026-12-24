from django.db import models
from django.db.models import Q

from circulation.models import CAMPUS_CHOICES, BookTitle
from rooms.library_policy import CAMPUS_NAMES


class SaleItem(models.Model):
    """Copies for sale, kept apart from the lending copies in circulation."""

    title = models.ForeignKey(BookTitle, on_delete=models.PROTECT, related_name="sale_items")
    campus = models.CharField(max_length=1, choices=CAMPUS_CHOICES)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("title__title", "campus", "pk")
        constraints = [
            models.UniqueConstraint(fields=["title", "campus"], name="sale_one_per_title_campus"),
            models.CheckConstraint(condition=Q(price__gt=0), name="sale_price_above_zero"),
            models.CheckConstraint(condition=Q(campus__in=CAMPUS_NAMES), name="sale_valid_campus"),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_campus_display()})"


class StockSubmission(models.Model):
    """One-use form token, so a repeated submit cannot add stock twice."""

    token = models.UUIDField(primary_key=True, editable=False)
    item = models.ForeignKey(SaleItem, on_delete=models.CASCADE)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    stock_change = models.IntegerField()
