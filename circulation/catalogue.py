from django.db.models import Count, Q

from rooms.library_policy import CAMPUS_NAMES

from .models import BookCopy, BookHold, BookTitle


def title_match(query):
    return Q(title__icontains=query) | Q(author__icontains=query) | Q(subject__icontains=query)


def search_titles(query, campus):
    if campus not in CAMPUS_NAMES:
        raise ValueError("Unknown library campus.")
    copy_filter = Q(copies__campus=campus)
    return BookTitle.objects.filter(title_match(query), copies__campus=campus).annotate(
        available_count=Count("copies", filter=copy_filter & Q(copies__status=BookCopy.Status.AVAILABLE), distinct=True),
        ready_count=Count("copies", filter=copy_filter & Q(copies__status=BookCopy.Status.HELD), distinct=True),
        loan_count=Count("copies", filter=copy_filter & Q(copies__status=BookCopy.Status.ON_LOAN), distinct=True),
        unavailable_count=Count("copies", filter=copy_filter & Q(copies__status=BookCopy.Status.UNAVAILABLE), distinct=True),
        waiting_count=Count("holds", filter=Q(holds__campus=campus, holds__status=BookHold.Status.WAITING), distinct=True),
    ).order_by("title", "catalogue_code")


def inventory_titles():
    available = Q(copies__status=BookCopy.Status.AVAILABLE)
    return BookTitle.objects.annotate(
        copy_count=Count("copies"),
        available_count=Count("copies", filter=available),
        melbourne_count=Count("copies", filter=Q(copies__campus="M")),
        sydney_count=Count("copies", filter=Q(copies__campus="S")),
        melbourne_available=Count("copies", filter=available & Q(copies__campus="M")),
        sydney_available=Count("copies", filter=available & Q(copies__campus="S")),
        held_count=Count("copies", filter=Q(copies__status=BookCopy.Status.HELD)),
        loan_count=Count("copies", filter=Q(copies__status=BookCopy.Status.ON_LOAN)),
        unavailable_count=Count("copies", filter=Q(copies__status=BookCopy.Status.UNAVAILABLE)),
    ).order_by("title", "catalogue_code")
