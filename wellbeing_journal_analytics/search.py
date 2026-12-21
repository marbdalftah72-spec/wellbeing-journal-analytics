"""Composable entry search: filters, full-text, sorting, pagination."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from .exceptions import ValidationError
from .models import JournalEntry
from .sentiment import analyze_sentiment
from .utils import normalize_label, parse_date

SORT_FIELDS = ("date", "mood", "energy", "stress", "sleep_hours",
               "sleep_quality", "wellbeing_index")


@dataclass
class EntryQuery:
    """All set filters must match (logical AND)."""

    start_date: str | None = None
    end_date: str | None = None
    min_mood: float | None = None
    max_mood: float | None = None
    min_energy: float | None = None
    max_stress: float | None = None
    min_sleep_hours: float | None = None
    tags: list[str] = field(default_factory=list)        # entry must have all
    any_tags: list[str] = field(default_factory=list)    # entry must have one
    activities: list[str] = field(default_factory=list)
    text: str = ""                                       # notes/tags/activities
    sentiment_label: str | None = None
    sort_by: str = "date"
    descending: bool = False
    limit: int | None = None
    offset: int = 0

    def validate(self) -> None:
        errors: dict[str, list[str]] = {}
        for name in ("start_date", "end_date"):
            value = getattr(self, name)
            if value:
                try:
                    parse_date(value)
                except ValueError as exc:
                    errors[name] = [str(exc)]
        if (self.start_date and self.end_date
                and self.start_date > self.end_date):
            errors["end_date"] = ["must not be before start_date"]
        if self.sort_by not in SORT_FIELDS:
            errors["sort_by"] = [f"must be one of {', '.join(SORT_FIELDS)}"]
        if self.limit is not None and self.limit < 0:
            errors["limit"] = ["must be >= 0"]
        if self.offset < 0:
            errors["offset"] = ["must be >= 0"]
        if self.sentiment_label not in (None, "positive", "negative",
                                        "neutral", "mixed"):
            errors["sentiment_label"] = ["unknown sentiment label"]
        if errors:
            raise ValidationError(errors)


def _matches(entry: JournalEntry, query: EntryQuery,
             start: date | None, end: date | None) -> bool:
    if start and entry.day < start:
        return False
    if end and entry.day > end:
        return False
    checks = [
        (query.min_mood, entry.mood, "ge"), (query.max_mood, entry.mood, "le"),
        (query.min_energy, entry.energy, "ge"),
        (query.max_stress, entry.stress, "le"),
        (query.min_sleep_hours, entry.sleep_hours, "ge"),
    ]
    for bound, value, op in checks:
        if bound is None:
            continue
        if value is None:
            return False
        if op == "ge" and value < bound:
            return False
        if op == "le" and value > bound:
            return False
    entry_tags = {normalize_label(t) for t in entry.tags}
    if query.tags and not {normalize_label(t) for t in query.tags} <= entry_tags:
        return False
    if query.any_tags and not (
            {normalize_label(t) for t in query.any_tags} & entry_tags):
        return False
    entry_activities = {normalize_label(a) for a in entry.activities}
    if query.activities and not (
            {normalize_label(a) for a in query.activities} <= entry_activities):
        return False
    if query.text:
        haystack = " ".join([entry.notes, entry.weather, entry.location,
                             *entry.tags, *entry.activities,
                             *entry.gratitude]).lower()
        if query.text.lower() not in haystack:
            return False
    if query.sentiment_label:
        if analyze_sentiment(entry.notes)["label"] != query.sentiment_label:
            return False
    return True


def search_entries(entries: list[JournalEntry],
                   query: EntryQuery) -> dict[str, Any]:
    """Run ``query``; returns ``{total, offset, limit, results}``."""
    query.validate()
    start = parse_date(query.start_date) if query.start_date else None
    end = parse_date(query.end_date) if query.end_date else None
    matched = [e for e in entries if _matches(e, query, start, end)]

    def sort_key(entry: JournalEntry):
        if query.sort_by == "date":
            return entry.date
        if query.sort_by == "wellbeing_index":
            return entry.wellbeing_index()
        value = entry.score(query.sort_by)
        return -1.0 if value is None else value

    matched.sort(key=sort_key, reverse=query.descending)
    total = len(matched)
    page = matched[query.offset:]
    if query.limit is not None:
        page = page[:query.limit]
    return {"total": total, "offset": query.offset, "limit": query.limit,
            "results": [e.to_dict() for e in page]}


def query_from_dict(data: dict[str, Any]) -> EntryQuery:
    known = {f for f in EntryQuery.__dataclass_fields__}  # type: ignore[attr-defined]
    unknown = set(data) - known
    if unknown:
        raise ValidationError(
            {name: ["unknown filter"] for name in sorted(unknown)})
    return EntryQuery(**data)
