import secrets

from django.contrib.auth.models import Group, User
from django.db import transaction
from django.db.models import Q

from .emails import canonical_email
from .models import MemberProfile


def new_member_number():
    while True:
        number = str(secrets.randbelow(90_000_000) + 10_000_000)
        if not User.objects.filter(username=number).exists():
            return number


def create_account(user, role, *, address=None, phone=""):
    # The IMMEDIATE transaction holds the write lock, so a free number stays free until saved.
    with transaction.atomic():
        user.username = new_member_number()
        user.save()
        user.groups.add(Group.objects.get_or_create(name=role)[0])
        if address is not None:
            MemberProfile.objects.create(user=user, address=address, phone=phone)
    return user


def member_number_for(identifier):
    """Member number for a typed number or email. An unknown value comes back, spaces removed."""
    identifier = "".join(identifier.split())
    if "@" in identifier:
        return User.objects.filter(email__iexact=canonical_email(identifier)).values_list("username", flat=True).first() or identifier
    return identifier


def person_label(user):
    name = user.get_full_name()
    return f"{name} ({user.username})" if name else user.username


def person_match(prefix, query):
    """Every word of the query must appear in the number, a name or the email."""
    path = f"{prefix}__" if prefix else ""
    match = Q()
    words = query.replace("(", " ").replace(")", " ").split()
    if query.strip() and not words:
        return Q(**{f"{path}pk__in": []})
    for word in words:
        any_field = Q()
        for field in ("username", "first_name", "last_name", "email"):
            value = canonical_email(word) if field == "email" else word
            any_field |= Q(**{f"{path}{field}__icontains": value})
        match &= any_field
    return match
