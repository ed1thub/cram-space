from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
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


class Order(models.Model):
    """One title bought for pickup. Title, library and price are as paid."""

    class Status(models.TextChoices):
        PAID = "paid", "Paid"
        COLLECTED = "collected", "Collected"
        REFUNDED = "refunded", "Refunded"

    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="book_orders")
    item = models.ForeignKey(SaleItem, on_delete=models.PROTECT, related_name="orders")
    book_title = models.CharField(max_length=200)
    campus = models.CharField(max_length=1, choices=CAMPUS_CHOICES)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.PAID)
    card_last4 = models.CharField(max_length=4)
    checkout_token = models.UUIDField()
    paid_at = models.DateTimeField()
    collected_at = models.DateTimeField(null=True, blank=True)
    # Empty on orders refunded before this was recorded, because the collector is not known.
    collected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="collected_orders"
    )
    refunded_at = models.DateTimeField(null=True, blank=True)
    # The staff member who acted last: the refunder of a refunded order, or empty if the member refunded it.
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="handled_orders"
    )
    refund_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ("-paid_at", "-pk")
        constraints = [
            models.UniqueConstraint(fields=["member", "checkout_token"], name="order_one_per_checkout_token"),
            models.CheckConstraint(
                condition=Q(status__in=("paid", "collected", "refunded")), name="order_valid_status"
            ),
            models.CheckConstraint(condition=Q(quantity__range=(1, 5)), name="order_quantity_1_to_5"),
            models.CheckConstraint(condition=Q(unit_price__gt=0), name="order_price_above_zero"),
            models.CheckConstraint(condition=Q(campus__in=CAMPUS_NAMES), name="order_valid_campus"),
            models.CheckConstraint(
                condition=Q(status="paid", collected_at__isnull=True, refunded_at__isnull=True)
                | Q(status="collected", collected_at__isnull=False, refunded_at__isnull=True)
                | Q(status="refunded", refunded_at__isnull=False),
                name="order_status_timestamps",
            ),
        ]

    def __str__(self):
        return self.number

    @property
    def number(self):
        return f"CS-{self.pk:06d}"

    @property
    def total(self):
        return self.unit_price * self.quantity

    @property
    def gst(self):
        return (self.total / 11).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
