from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from rooms.library_policy import CAMPUS_NAMES

CAMPUS_CHOICES = tuple(CAMPUS_NAMES.items())


class BookTitle(models.Model):
    catalogue_code = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=160)
    subject = models.CharField(max_length=120)
    isbn = models.CharField(max_length=17, blank=True)

    class Meta:
        ordering = ("title", "catalogue_code")

    def __str__(self):
        return self.title


class BookCopy(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        HELD = "held", "Held"
        ON_LOAN = "on_loan", "On loan"
        UNAVAILABLE = "unavailable", "Unavailable"

    title = models.ForeignKey(BookTitle, on_delete=models.PROTECT, related_name="copies")
    code = models.CharField(max_length=40, unique=True)
    campus = models.CharField(max_length=1, choices=CAMPUS_CHOICES)
    location = models.CharField(max_length=150)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AVAILABLE)

    class Meta:
        ordering = ("code",)
        constraints = [
            models.CheckConstraint(condition=Q(campus__in=CAMPUS_NAMES), name="copy_valid_campus"),
            models.CheckConstraint(
                condition=Q(status__in=["available", "held", "on_loan", "unavailable"]),
                name="copy_valid_status",
            ),
        ]

    def __str__(self):
        return self.code


class CopyRegistration(models.Model):
    token = models.UUIDField(primary_key=True, editable=False)
    title = models.ForeignKey(BookTitle, on_delete=models.PROTECT)
    staff = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    campus = models.CharField(max_length=1, choices=CAMPUS_CHOICES)
    location = models.CharField(max_length=150)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(campus__in=CAMPUS_NAMES), name="registration_valid_campus"),
            models.CheckConstraint(condition=Q(quantity__range=(1, 1000)), name="registration_valid_quantity"),
        ]


class BookHold(models.Model):
    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        READY = "ready", "Ready"
        FULFILLED = "fulfilled", "Fulfilled"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="book_holds")
    title = models.ForeignKey(BookTitle, on_delete=models.PROTECT, related_name="holds")
    campus = models.CharField(max_length=1, choices=CAMPUS_CHOICES)
    booking = models.ForeignKey("bookings.Booking", on_delete=models.PROTECT, null=True, blank=True, related_name="book_holds")
    copy = models.ForeignKey(BookCopy, on_delete=models.PROTECT, null=True, blank=True, related_name="holds")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.WAITING)
    requested_at = models.DateTimeField()
    ready_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    request_token = models.UUIDField(default=uuid4, editable=False)

    class Meta:
        ordering = ("requested_at", "pk")
        indexes = [models.Index(fields=["title", "campus", "status", "requested_at"])]
        constraints = [
            models.UniqueConstraint(fields=["student", "request_token"], name="hold_unique_request"),
            models.UniqueConstraint(
                fields=["student", "title", "campus"],
                condition=Q(status__in=["waiting", "ready"]),
                name="hold_one_active_per_student_title_campus",
            ),
            models.UniqueConstraint(
                fields=["copy"], condition=Q(status="ready"), name="hold_one_ready_per_copy"
            ),
            models.CheckConstraint(condition=Q(campus__in=CAMPUS_NAMES), name="hold_valid_campus"),
            models.CheckConstraint(
                condition=Q(status__in=["waiting", "ready", "fulfilled", "cancelled", "expired"]),
                name="hold_valid_status",
            ),
            models.CheckConstraint(
                condition=~Q(status="waiting") | (
                    Q(copy__isnull=True, ready_at__isnull=True)
                    & (Q(booking__isnull=True, expires_at__isnull=True)
                       | Q(booking__isnull=False, expires_at__isnull=False))
                ),
                name="hold_waiting_fields",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=["ready", "fulfilled"])
                | Q(copy__isnull=False, ready_at__isnull=False, expires_at__isnull=False),
                name="hold_ready_fields",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["waiting", "ready"], closed_at__isnull=True)
                | Q(status__in=["fulfilled", "cancelled", "expired"], closed_at__isnull=False),
                name="hold_closed_fields",
            ),
            models.CheckConstraint(
                condition=Q(ready_at__isnull=True) | Q(ready_at__gte=F("requested_at")),
                name="hold_ready_after_request",
            ),
            models.CheckConstraint(
                condition=Q(ready_at__isnull=True) | Q(expires_at__gt=F("ready_at")),
                name="hold_expiry_after_ready",
            ),
        ]


class BookLoan(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="book_loans")
    copy = models.ForeignKey(BookCopy, on_delete=models.PROTECT, related_name="loans")
    hold = models.OneToOneField(BookHold, on_delete=models.PROTECT, null=True, blank=True, related_name="loan")
    checked_out_at = models.DateTimeField()
    due_at = models.DateTimeField()
    returned_at = models.DateTimeField(null=True, blank=True)
    renewal_count = models.PositiveSmallIntegerField(default=0)
    confirmation_token = models.UUIDField(default=uuid4, unique=True, editable=False)

    class Meta:
        ordering = ("due_at", "pk")
        constraints = [
            models.UniqueConstraint(
                fields=["copy"], condition=Q(returned_at__isnull=True), name="loan_one_active_per_copy"
            ),
            models.CheckConstraint(condition=Q(renewal_count__range=(0, 1)), name="loan_valid_renewals"),
            models.CheckConstraint(condition=Q(due_at__gt=F("checked_out_at")), name="loan_due_after_checkout"),
            models.CheckConstraint(
                condition=Q(returned_at__isnull=True) | Q(returned_at__gte=F("checked_out_at")),
                name="loan_return_after_checkout",
            ),
        ]


class CirculationEvent(models.Model):
    class Kind(models.TextChoices):
        REQUESTED = "requested", "Requested"
        READY = "ready", "Ready"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"
        ROOM_CLOSED = "room_closed", "Room closed"
        CHECKOUT = "checkout", "Checkout"
        RENEWED = "renewed", "Renewed"
        RETURNED = "returned", "Returned"
        COPY_STATUS = "copy_status", "Copy status"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    at = models.DateTimeField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    hold = models.ForeignKey(BookHold, on_delete=models.PROTECT, null=True, blank=True, related_name="events")
    copy = models.ForeignKey(BookCopy, on_delete=models.PROTECT, null=True, blank=True, related_name="events")
    loan = models.ForeignKey(BookLoan, on_delete=models.PROTECT, null=True, blank=True, related_name="events")
    reason = models.TextField(blank=True)

    class Meta:
        ordering = ("-at", "-pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=["requested", "ready", "cancelled", "expired", "room_closed",
                                      "checkout", "renewed", "returned", "copy_status"]),
                name="circulation_event_valid_kind",
            ),
            models.CheckConstraint(
                condition=Q(hold__isnull=False) | Q(copy__isnull=False) | Q(loan__isnull=False),
                name="circulation_event_has_subject",
            ),
        ]
