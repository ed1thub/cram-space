import re
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


CAMPUS_NAMES = {"M": "Melbourne", "S": "Sydney"}
ROOM_CAPACITIES = {"pod": 2, "squad": 4, "max": 6}
FIRST_SLOT_HOUR = 9
CLOSING_HOUR = 18
_CODE_PATTERN = re.compile(r"([MS])L-(0[1-9]|1[0-9]|20)")


def library_campus(code: str | None) -> str | None:
    match = _CODE_PATTERN.fullmatch(code or "")
    return match[1] if match else None


def library_room_type(code: str | None) -> str | None:
    match = _CODE_PATTERN.fullmatch(code or "")
    if not match:
        return None
    number = int(match[2])
    if number <= 7:
        return "pod"
    if number <= 15:
        return "squad"
    return "max"


def library_room_capacity(code: str | None) -> int | None:
    return ROOM_CAPACITIES.get(library_room_type(code))


def library_codes(campus: str, room_type: str | None = None) -> tuple[str, ...]:
    if campus not in CAMPUS_NAMES:
        raise ValueError("Unknown library campus.")
    codes = tuple(f"{campus}L-{number:02d}" for number in range(1, 21))
    if room_type is None:
        return codes
    return tuple(code for code in codes if library_room_type(code) == room_type)


def library_timezone(campus: str) -> ZoneInfo:
    return ZoneInfo(f"Australia/{CAMPUS_NAMES[campus]}")


def library_day_bounds(day: date, campus: str) -> tuple[datetime, datetime]:
    zone = library_timezone(campus)
    return (
        datetime.combine(day, time(FIRST_SLOT_HOUR), tzinfo=zone),
        datetime.combine(day, time(CLOSING_HOUR), tzinfo=zone),
    )


def is_library_slot(slot) -> bool:
    campus = slot.room.library_campus
    if not campus or not slot.starts_at or not slot.ends_at:
        return False
    if slot.starts_at.utcoffset() is None or slot.ends_at.utcoffset() is None:
        return False
    start = slot.starts_at.astimezone(library_timezone(campus))
    opens, closes = library_day_bounds(start.date(), campus)
    start_utc = start.astimezone(UTC)
    end_utc = slot.ends_at.astimezone(UTC)
    return (
        start == start.replace(minute=0, second=0, microsecond=0)
        and end_utc - start_utc == timedelta(hours=1)
        and opens.astimezone(UTC) <= start_utc
        and end_utc <= closes.astimezone(UTC)
    )
