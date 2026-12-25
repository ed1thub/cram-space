from collections import defaultdict
from datetime import UTC
from functools import wraps
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef

from accounts.roles import STAFF, MEMBER, application_role
from bookings.models import Booking
from rooms.library_policy import CAMPUS_NAMES, is_library_slot

from . import clock, policy
from .models import BookCopy, BookHold, BookLoan, BookTitle, CirculationEvent, CopyRegistration


class CirculationError(ValueError):
    pass


ACTIVE_HOLDS = (BookHold.Status.WAITING, BookHold.Status.READY)


def require_role(user, role):
    if (
        application_role(user) != role
        or not get_user_model().objects.filter(pk=user.pk, is_active=True).exists()
    ):
        raise PermissionDenied


def token_value(value):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError) as error:
        raise CirculationError("A valid confirmation token is required.") from error


def eligible_queues(title_ids, at):
    """Waiting requests that can be served now, oldest first, by title and campus."""
    queues = defaultdict(list)
    holds = BookHold.objects.filter(
        title_id__in=title_ids, status=BookHold.Status.WAITING, student__is_active=True
    ).exclude(Exists(overdue_loans(at).filter(student=OuterRef("student")))).exclude(
        student__in=members_at_loan_limit()
    ).select_related("student", "booking__slot__room").prefetch_related("student__groups")
    for hold in holds:
        if application_role(hold.student) != MEMBER:
            continue
        if hold.booking_id and (
            hold.expires_at <= at
            or not session_matches(hold.booking, hold.student_id, hold.campus)
            or not policy.session_window(hold.booking, at)
        ):
            continue
        queues[hold.title_id, hold.campus].append(hold)
    return queues


def eligible_waiting(title_id, campus, at):
    return eligible_queues([title_id], at)[title_id, campus]


def overdue_loans(at):
    return BookLoan.objects.filter(returned_at__isnull=True, due_at__lte=at)


def has_overdue_loan(student, at):
    return overdue_loans(at).filter(student=student).exists()


def members_at_loan_limit():
    return BookLoan.objects.filter(returned_at__isnull=True).values("student").annotate(
        active=Count("pk")).filter(active__gte=policy.MAX_ACTIVE_LOANS).values_list("student", flat=True)


def renewal_block_reason(loan, at, queues=None):
    """Pass queues when checking many loans, so each one does not query again."""
    if loan.returned_at is not None or at >= loan.due_at or loan.renewal_count >= policy.MAX_RENEWALS:
        return "Only a current, not-yet-due loan can be renewed once."
    key = (loan.copy.title_id, loan.copy.campus)
    queue = eligible_waiting(*key, at) if queues is None else queues[key]
    if any(hold.student_id != loan.student_id for hold in queue):
        return "Another member is waiting for this title at the lending library."
    return ""


def session_matches(booking, student_id, campus):
    return (
        booking.student_id == student_id
        and booking.slot.room.library_campus == campus
        and is_library_slot(booking.slot)
    )


def close_hold_locked(hold, actor, kind, at, reason):
    if hold.status not in ACTIVE_HOLDS:
        raise CirculationError("Only uncollected requests can be closed.")
    if hold.status == BookHold.Status.READY:
        copy = BookCopy.objects.get(pk=hold.copy_id)
        if (
            (copy.title_id, copy.campus) != (hold.title_id, hold.campus)
            or copy.status != BookCopy.Status.HELD
            or copy.loans.filter(returned_at__isnull=True).exists()
        ):
            raise IntegrityError("The ready copy is not in library custody.")
        copy.status = BookCopy.Status.AVAILABLE
        copy.save(update_fields=["status"])
    hold.status = BookHold.Status.EXPIRED if kind == CirculationEvent.Kind.EXPIRED else BookHold.Status.CANCELLED
    hold.closed_at = at
    hold.save(update_fields=["status", "closed_at"])
    CirculationEvent.objects.create(kind=kind, actor=actor, at=at, hold=hold, copy_id=hold.copy_id, reason=reason)
    return hold


def expire_due_holds_locked(at):
    holds = BookHold.objects.filter(status__in=ACTIVE_HOLDS, expires_at__lte=at)
    count = 0
    for hold in holds:
        close_hold_locked(hold, None, CirculationEvent.Kind.EXPIRED, at, "Pickup deadline reached.")
        count += 1
    return count


@transaction.atomic
def expire_due_holds():
    return expire_due_holds_locked(clock.now())


def circulation_write(action):
    """Commit due expiry even when a subsequent eligibility check rejects an action."""
    @wraps(action)
    def wrapped(*args, **kwargs):
        with transaction.atomic():
            at = clock.now()
            expire_due_holds_locked(at)
            try:
                with transaction.atomic():
                    return action(*args, **kwargs, at=at)
            except CirculationError as rejection:
                error = rejection
        raise error
    return wrapped


@circulation_write
def set_copy_unavailable(copy_id, staff, unavailable, *, at):
    require_role(staff, STAFF)
    copy = BookCopy.objects.get(pk=copy_id)
    if (
        copy.status not in (BookCopy.Status.AVAILABLE, BookCopy.Status.UNAVAILABLE)
        or copy.holds.filter(status=BookHold.Status.READY).exists()
        or copy.loans.filter(returned_at__isnull=True).exists()
    ):
        raise CirculationError("Only an unencumbered copy can change availability.")
    status = BookCopy.Status.UNAVAILABLE if unavailable else BookCopy.Status.AVAILABLE
    if copy.status != status:
        copy.status = status
        copy.save(update_fields=["status"])
        CirculationEvent.objects.create(
            kind=CirculationEvent.Kind.COPY_STATUS, at=at, actor=staff, copy=copy, reason=status
        )
    return copy


@circulation_write
def request_hold(student, title_id, campus, *, request_token, booking_id=None, at):
    require_role(student, MEMBER)
    token = token_value(request_token)
    existing = BookHold.objects.filter(student=student, request_token=token).first()
    if existing:
        if (existing.title_id, existing.campus, existing.booking_id) != (title_id, campus, booking_id):
            raise CirculationError("This request token was already used for a different request.")
        return existing
    if has_overdue_loan(student, at):
        raise CirculationError("You have an overdue loan. Return it before requesting another book.")

    if campus not in CAMPUS_NAMES:
        raise CirculationError("Choose a valid pickup library.")
    title = BookTitle.objects.get(pk=title_id)
    if not title.copies.filter(campus=campus).exists():
        raise CirculationError("This title has no copies at the selected library.")
    if BookHold.objects.filter(student=student, title=title, campus=campus, status__in=ACTIVE_HOLDS).exists():
        raise CirculationError("You already have an active request for this title and library.")
    booking = None
    if booking_id is not None:
        booking = Booking.objects.select_related("slot__room").get(pk=booking_id, student=student)
        if not session_matches(booking, student.pk, campus) or not policy.session_window(booking, at):
            raise CirculationError("Choose an owned room at the same library within the eligible pickup window.")
    hold = BookHold.objects.create(
        student=student, title=title, campus=campus, requested_at=at, request_token=token,
        booking=booking, expires_at=booking.slot.ends_at if booking else None,
    )
    CirculationEvent.objects.create(kind=CirculationEvent.Kind.REQUESTED, at=at, actor=student, hold=hold)
    return hold


@circulation_write
def mark_hold_ready(staff, hold_id, copy_id, *, at):
    require_role(staff, STAFF)
    hold = BookHold.objects.get(pk=hold_id)
    if hold.status == BookHold.Status.READY and hold.copy_id == copy_id:
        return hold
    queue = eligible_waiting(hold.title_id, hold.campus, at)
    if hold.status != BookHold.Status.WAITING or not queue or queue[0].pk != hold.pk:
        raise CirculationError("Only the earliest eligible waiting request can receive a copy.")
    copy = BookCopy.objects.get(pk=copy_id)
    if (
        (copy.title_id, copy.campus) != (hold.title_id, hold.campus)
        or copy.status != BookCopy.Status.AVAILABLE
        or copy.holds.filter(status=BookHold.Status.READY).exists()
        or copy.loans.filter(returned_at__isnull=True).exists()
    ):
        raise CirculationError("Choose an available copy of this title at the pickup library.")
    copy.status = BookCopy.Status.HELD
    copy.save(update_fields=["status"])
    hold.status = BookHold.Status.READY
    hold.copy = copy
    hold.ready_at = at
    hold.expires_at = at.astimezone(UTC) + policy.READY_WINDOW
    if hold.booking_id:
        hold.expires_at = min(hold.expires_at, hold.booking.slot.ends_at)
    hold.save(update_fields=["status", "copy", "ready_at", "expires_at"])
    CirculationEvent.objects.create(kind=CirculationEvent.Kind.READY, at=at, actor=staff, hold=hold, copy=copy)
    return hold


@circulation_write
def cancel_hold(student, hold_id, *, at):
    require_role(student, MEMBER)
    hold = BookHold.objects.get(pk=hold_id, student=student)
    if hold.status == BookHold.Status.CANCELLED:
        return hold
    return close_hold_locked(hold, student, CirculationEvent.Kind.CANCELLED, at, "Member cancelled pickup.")


@circulation_write
def checkout(staff, student_id, copy_id, *, confirmation_token, hold_id=None, at):
    require_role(staff, STAFF)
    token = token_value(confirmation_token)
    existing = BookLoan.objects.filter(confirmation_token=token).first()
    if existing:
        if (existing.student_id, existing.copy_id, existing.hold_id) != (student_id, copy_id, hold_id):
            raise CirculationError("This checkout token belongs to a different checkout.")
        return existing
    student = get_user_model().objects.get(pk=student_id)
    if not student.is_active or application_role(student) != MEMBER:
        raise CirculationError("Select an active Member account.")
    if has_overdue_loan(student, at):
        raise CirculationError("This member has an overdue loan. Return it before borrowing another book.")
    if members_at_loan_limit().filter(student=student).exists():
        raise CirculationError("The member already has five active loans.")
    copy = BookCopy.objects.get(pk=copy_id)
    if copy.loans.filter(returned_at__isnull=True).exists():
        raise CirculationError("This copy is already on loan.")
    hold = None
    if hold_id is not None:
        hold = BookHold.objects.select_related("booking__slot__room").get(pk=hold_id)
        if hold.booking_id and (
            not session_matches(hold.booking, student_id, copy.campus)
            or hold.booking.status not in (Booking.Status.RESERVED, Booking.Status.CHECKED_IN)
            or at >= hold.booking.slot.ends_at
        ):
            raise CirculationError("The linked pickup is no longer eligible for collection.")
        if (
            hold.status != BookHold.Status.READY
            or (hold.student_id, hold.copy_id, hold.title_id, hold.campus)
               != (student_id, copy_id, copy.title_id, copy.campus)
            or copy.status != BookCopy.Status.HELD
        ):
            raise CirculationError("Only the confirmed borrower can collect this exact ready copy.")
    elif (
        copy.status != BookCopy.Status.AVAILABLE
        or copy.holds.filter(status=BookHold.Status.READY).exists()
        or eligible_waiting(copy.title_id, copy.campus, at)
    ):
        raise CirculationError("This copy is unavailable for direct checkout. Honour the waiting queue first.")

    loan = BookLoan.objects.create(
        student=student, copy=copy, hold=hold, checked_out_at=at,
        due_at=policy.loan_due_at(at, copy.campus), confirmation_token=token,
    )
    copy.status = BookCopy.Status.ON_LOAN
    copy.save(update_fields=["status"])
    if hold:
        hold.status = BookHold.Status.FULFILLED
        hold.closed_at = at
        hold.save(update_fields=["status", "closed_at"])
    CirculationEvent.objects.create(
        kind=CirculationEvent.Kind.CHECKOUT, at=at, actor=staff, loan=loan, hold=hold, copy=copy
    )
    return loan


@circulation_write
def renew_loan(actor, loan_id, *, at):
    role = application_role(actor)
    if role not in (STAFF, MEMBER):
        raise PermissionDenied
    require_role(actor, role)
    loans = BookLoan.objects.select_related("copy")
    if role == MEMBER:
        loans = loans.filter(student=actor)
    loan = loans.get(pk=loan_id)
    reason = renewal_block_reason(loan, at)
    if reason:
        raise CirculationError(reason)
    loan.due_at = policy.renewal_due_at(loan.due_at, loan.copy.campus)
    loan.renewal_count += 1
    loan.save(update_fields=["due_at", "renewal_count"])
    CirculationEvent.objects.create(kind=CirculationEvent.Kind.RENEWED, at=at, actor=actor, loan=loan, copy=loan.copy)
    return loan


@circulation_write
def return_loan(staff, loan_id, *, at):
    require_role(staff, STAFF)
    loan = BookLoan.objects.select_related("copy").get(pk=loan_id)
    if loan.returned_at is not None:
        return loan
    if loan.copy.status != BookCopy.Status.ON_LOAN:
        raise CirculationError("Only an active physical loan can be returned.")
    if at < loan.checked_out_at:
        raise CirculationError("Return time cannot precede checkout.")
    loan.returned_at = at
    loan.save(update_fields=["returned_at"])
    loan.copy.status = BookCopy.Status.AVAILABLE
    loan.copy.save(update_fields=["status"])
    CirculationEvent.objects.create(kind=CirculationEvent.Kind.RETURNED, at=at, actor=staff, loan=loan, copy=loan.copy)
    return loan

@transaction.atomic
def close_session_holds(booking_id, *, actor, at, reason):
    """Close only the linked requests in the room action's writer transaction."""
    holds = BookHold.objects.filter(booking_id=booking_id, status__in=ACTIVE_HOLDS)
    count = 0
    for hold in holds:
        close_hold_locked(hold, actor, CirculationEvent.Kind.ROOM_CLOSED, at, reason)
        count += 1
    return count



@transaction.atomic
def register_copies(staff, title, campus, location, quantity, registration_token=None):
    require_role(staff, STAFF)
    if campus not in CAMPUS_NAMES or not location.strip() or not 1 <= quantity <= 1000:
        raise CirculationError("Choose a library, shelf location and a positive copy quantity.")
    if registration_token is not None:
        registration, created = CopyRegistration.objects.get_or_create(
            token=token_value(registration_token), defaults={"title": title, "staff": staff,
                "campus": campus, "location": location, "quantity": quantity},
        )
        if not created:
            if (registration.title_id, registration.staff_id, registration.campus, registration.location, registration.quantity) != (title.pk, staff.pk, campus, location, quantity):
                raise CirculationError("This copy registration was already submitted with different details.")
            return registration.quantity
    at = clock.now()
    prefix = f"{campus}-T{title.pk}-"
    existing = set(BookCopy.objects.filter(code__startswith=prefix).values_list("code", flat=True))
    copies = []
    sequence = 1
    while len(copies) < quantity:
        code = f"{prefix}{sequence:04d}"
        sequence += 1
        if code not in existing:
            copies.append(BookCopy(title=title, campus=campus, location=location, code=code))
    BookCopy.objects.bulk_create(copies)
    CirculationEvent.objects.bulk_create([
        CirculationEvent(kind=CirculationEvent.Kind.COPY_STATUS, at=at, actor=staff, copy=copy,
                         reason="Physical copy registered as available.")
        for copy in copies
    ])
    return quantity
