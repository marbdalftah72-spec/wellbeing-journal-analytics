"""Small, dependency-free helpers shared across subsystems."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Iterable, Iterator, Sequence, TypeVar

T = TypeVar("T")

DATE_FORMAT = "%Y-%m-%d"


def parse_date(value: str | date) -> date:
    """Parse an ISO ``YYYY-MM-DD`` string (or pass a date through).

    Raises ``ValueError`` with a friendly message on bad input.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(f"expected a date string, got {type(value).__name__}")
    text = value.strip()
    try:
        return datetime.strptime(text, DATE_FORMAT).date()
    except ValueError:
        raise ValueError(f"invalid date {value!r}; expected YYYY-MM-DD") from None


def format_date(value: date) -> str:
    return value.strftime(DATE_FORMAT)


def date_range(start: date, end: date) -> Iterator[date]:
    """Yield every date from ``start`` to ``end`` inclusive."""
    if end < start:
        return
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def days_between(start: date, end: date) -> int:
    return (end - start).days


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def round2(value: float | None) -> float | None:
    return None if value is None else round(float(value), 2)


def slugify(text: str) -> str:
    """Turn free text into a lowercase hyphenated slug (ASCII)."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    return slug or "untitled"


def normalize_label(text: str) -> str:
    """Normalize a tag/activity label: trim, collapse space, lowercase."""
    return re.sub(r"\s+", " ", text.strip().lower())


def dedupe_preserving_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def chunked(items: Sequence[T], size: int) -> Iterator[list[T]]:
    if size <= 0:
        raise ValueError("chunk size must be positive")
    for index in range(0, len(items), size):
        yield list(items[index : index + size])


def iso_week_key(value: date) -> str:
    iso = value.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def month_key(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


def weekday_name(value: date) -> str:
    return value.strftime("%A")


def parse_time_of_day(value: str) -> tuple[int, int]:
    """Parse ``HH:MM`` into ``(hour, minute)`` with range checks."""
    match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", value.strip())
    if not match:
        raise ValueError(f"invalid time {value!r}; expected HH:MM")
    return int(match.group(1)), int(match.group(2))


def minutes_since_midnight(value: str) -> int:
    hour, minute = parse_time_of_day(value)
    return hour * 60 + minute
