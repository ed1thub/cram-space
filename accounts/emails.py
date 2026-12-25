"""One stored form per email address. No model imports: migrations use this module."""
import unicodedata
from collections import defaultdict

from django.db import IntegrityError


def canonical_email(value):
    """Trimmed, lower case, composed letters, and xn-- domain labels written in Unicode."""
    value = unicodedata.normalize("NFC", value.strip().lower())
    local, at, domain = value.rpartition("@")
    labels = []
    for label in domain.split("."):
        if at and label.startswith("xn--"):
            try:
                decoded = unicodedata.normalize("NFC", label[4:].encode("ascii").decode("punycode").lower())
            except (UnicodeError, OverflowError, ValueError):
                decoded = label
            # A label with only ASCII letters needed no encoding, so it is not a real one.
            label = label if decoded.isascii() else decoded
        labels.append(label)
    return f"{local}{at}{'.'.join(labels)}"


def canonical_changes(users):
    """Emails to rewrite, by primary key. Refuses to choose when two accounts would share one."""
    owners = defaultdict(list)
    changes = {}
    for pk, email in users.exclude(email="").order_by("pk").values_list("pk", "email"):
        canonical = canonical_email(email)
        owners[canonical].append(pk)
        if canonical != email:
            changes[pk] = canonical
    shared = [", ".join(map(str, pks)) for pks in owners.values() if len(pks) > 1]
    if shared:
        raise IntegrityError(
            f"Accounts share an email. Primary keys: {'; '.join(shared)}. Nothing was changed. "
            "Give each account its own email as shown in the README, then migrate again."
        )
    return changes
