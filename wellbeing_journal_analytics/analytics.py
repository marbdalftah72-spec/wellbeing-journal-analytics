"""Higher-level analytics over journal entries.

Functions take lists of :class:`JournalEntry` (already date-sorted by the
store) and return JSON-friendly dictionaries/lists.  Fields are the numeric
entry attributes: mood, energy, stress, focus, social, sleep_hours,
sleep_quality — plus the derived ``wellbeing_index``.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from . import statistics as stats
from .exceptions import ValidationError
from .models import JournalEntry
from .utils import iso_week_key, month_key, weekday_name

NUMERIC_FIELDS = ("mood", "energy", "stress", "focus", "social",
                  "sleep_hours", "sleep_quality", "wellbeing_index")


def _check_field(field: str) -> None:
    if field not in NUMERIC_FIELDS:
        raise ValidationError(
            {"field": [f"must be one of {', '.join(NUMERIC_FIELDS)}"]})


def field_values(entries: list[JournalEntry], field: str) -> list[float | None]:
    _check_field(field)
    if field == "wellbeing_index":
        return [e.wellbeing_index() for e in entries]
    return [e.score(field) for e in entries]


def summary(entries: list[JournalEntry]) -> dict[str, Any]:
    """Headline counts, date span, per-field averages and consistency."""
    if not entries:
        return {"entries": 0, "first_date": None, "last_date": None,
                "averages": {}, "consistency": 0.0, "current_streak": 0,
                "longest_streak": 0}
    averages = {}
    for field in NUMERIC_FIELDS:
        avg = stats.mean(field_values(entries, field))
        averages[field] = None if avg is None else round(avg, 2)
    return {
        "entries": len(entries),
        "first_date": entries[0].date,
        "last_date": entries[-1].date,
        "averages": averages,
        "consistency": consistency(entries),
        "current_streak": current_streak(entries),
        "longest_streak": longest_streak(entries),
        "best_day": _extreme_day(entries, highest=True),
        "hardest_day": _extreme_day(entries, highest=False),
    }


def _extreme_day(entries: list[JournalEntry], highest: bool) -> dict | None:
    if not entries:
        return None
    pick = (max if highest else min)(entries, key=lambda e: e.wellbeing_index())
    return {"date": pick.date, "mood": pick.mood,
            "wellbeing_index": pick.wellbeing_index()}


def field_statistics(entries: list[JournalEntry], field: str) -> dict:
    return {"field": field, **stats.describe(field_values(entries, field))}


def trend_series(entries: list[JournalEntry], field: str = "mood",
                 window: int = 7) -> dict[str, Any]:
    """Raw values, rolling average, smoothing and linear trend for a field."""
    values = field_values(entries, field)
    points = [{"date": e.date, "value": v}
              for e, v in zip(entries, values)]
    rolling = stats.rolling_average(values, window)
    smoothed = stats.exponential_smoothing(values)
    for point, roll, smooth in zip(points, rolling, smoothed):
        point["rolling_average"] = roll
        point["smoothed"] = smooth
    xs = [i for i, v in enumerate(values) if v is not None]
    ys = [v for v in values if v is not None]
    regression = stats.linear_regression([float(x) for x in xs],
                                         [float(y) for y in ys])
    slope = regression["slope"]
    direction = ("insufficient data" if slope is None else
                 "improving" if slope > 0.01 else
                 "declining" if slope < -0.01 else "stable")
    if field == "stress" and direction in {"improving", "declining"}:
        direction = "declining" if direction == "improving" else "improving"
    return {"field": field, "window": window, "points": points,
            "regression": regression, "direction": direction}


def correlation(entries: list[JournalEntry], x_field: str, y_field: str,
                lag_days: int = 0) -> dict[str, Any]:
    """Pearson + Spearman correlation, optionally with ``y`` lagged.

    With ``lag_days=1`` each day's ``x`` is paired with the *next* calendar
    day's ``y`` (classic sleep-tonight vs mood-tomorrow analysis).  Pairing
    is by calendar date, so missing days simply drop out.
    """
    _check_field(x_field)
    _check_field(y_field)
    by_date = {e.day: e for e in entries}
    xs: list[float | None] = []
    ys: list[float | None] = []
    for entry in entries:
        partner = by_date.get(entry.day + timedelta(days=lag_days))
        if partner is None:
            continue
        x_val = (entry.wellbeing_index() if x_field == "wellbeing_index"
                 else entry.score(x_field))
        y_val = (partner.wellbeing_index() if y_field == "wellbeing_index"
                 else partner.score(y_field))
        xs.append(x_val)
        ys.append(y_val)
    r = stats.pearson(xs, ys)
    pairs = sum(1 for x, y in zip(xs, ys) if x is not None and y is not None)
    return {"x": x_field, "y": y_field, "lag_days": lag_days, "pairs": pairs,
            "pearson": r, "spearman": stats.spearman(xs, ys),
            "strength": stats.correlation_strength(r)}


def correlation_matrix(entries: list[JournalEntry]) -> dict[str, dict[str, float | None]]:
    matrix: dict[str, dict[str, float | None]] = {}
    for x_field in NUMERIC_FIELDS:
        row = {}
        for y_field in NUMERIC_FIELDS:
            row[y_field] = (1.0 if x_field == y_field else
                            correlation(entries, x_field, y_field)["pearson"])
        matrix[x_field] = row
    return matrix


def _entry_days(entries: list[JournalEntry]) -> set[date]:
    return {e.day for e in entries}


def current_streak(entries: list[JournalEntry], today: date | None = None,
                   grace_days: int = 0) -> int:
    """Consecutive journaling days ending today (or the latest entry)."""
    days = _entry_days(entries)
    if not days:
        return 0
    anchor = today or max(days)
    # Allow the streak to still count if the last entry is within grace.
    cursor = anchor
    skipped = 0
    while cursor not in days and skipped <= grace_days and cursor > min(days):
        cursor -= timedelta(days=1)
        skipped += 1
    if cursor not in days:
        return 0
    streak = 0
    while cursor in days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def longest_streak(entries: list[JournalEntry]) -> int:
    days = sorted(_entry_days(entries))
    if not days:
        return 0
    best = run = 1
    for previous, current in zip(days, days[1:]):
        run = run + 1 if (current - previous).days == 1 else 1
        best = max(best, run)
    return best


def consistency(entries: list[JournalEntry]) -> float:
    """Fraction of days in the journal's span that have an entry (0–1)."""
    if not entries:
        return 0.0
    span = (entries[-1].day - entries[0].day).days + 1
    return round(len(_entry_days(entries)) / span, 4)


def missing_days(entries: list[JournalEntry]) -> list[str]:
    if not entries:
        return []
    days = _entry_days(entries)
    result = []
    cursor = entries[0].day
    while cursor <= entries[-1].day:
        if cursor not in days:
            result.append(cursor.isoformat())
        cursor += timedelta(days=1)
    return result


def weekday_pattern(entries: list[JournalEntry], field: str = "mood") -> list[dict]:
    _check_field(field)
    buckets: dict[int, list[float]] = defaultdict(list)
    for entry, value in zip(entries, field_values(entries, field)):
        if value is not None:
            buckets[entry.day.weekday()].append(value)
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
             "Saturday", "Sunday"]
    return [{"weekday": names[i], "count": len(buckets.get(i, [])),
             "average": (round(stats.mean(buckets[i]), 2)
                         if buckets.get(i) else None)}
            for i in range(7)]


def period_averages(entries: list[JournalEntry], field: str = "mood",
                    period: str = "monthly") -> list[dict]:
    """Average of ``field`` grouped by ISO week, month or year."""
    _check_field(field)
    if period not in {"weekly", "monthly", "yearly"}:
        raise ValidationError({"period": ["must be weekly, monthly or yearly"]})
    buckets: dict[str, list[float]] = defaultdict(list)
    for entry, value in zip(entries, field_values(entries, field)):
        if value is None:
            continue
        key = (iso_week_key(entry.day) if period == "weekly"
               else month_key(entry.day) if period == "monthly"
               else str(entry.day.year))
        buckets[key].append(value)
    return [{"period": key, "count": len(values),
             "average": round(stats.mean(values), 2)}
            for key, values in sorted(buckets.items())]


def label_impact(entries: list[JournalEntry], kind: str = "activities",
                 field: str = "mood", min_count: int = 2) -> list[dict]:
    """Compare average ``field`` on days with vs. without each label.

    ``kind`` is ``activities`` or ``tags``.  Positive ``delta`` means days
    carrying the label score higher on average — association, not causation.
    """
    if kind not in {"activities", "tags"}:
        raise ValidationError({"kind": ["must be activities or tags"]})
    _check_field(field)
    overall = stats.mean(field_values(entries, field))
    with_label: dict[str, list[float]] = defaultdict(list)
    without_label: dict[str, list[float]] = defaultdict(list)
    labels: set[str] = set()
    for entry in entries:
        labels.update(getattr(entry, kind))
    for entry, value in zip(entries, field_values(entries, field)):
        if value is None:
            continue
        present = set(getattr(entry, kind))
        for label in labels:
            (with_label if label in present else without_label)[label].append(value)
    rows = []
    for label in sorted(labels):
        present_values = with_label[label]
        if len(present_values) < min_count:
            continue
        avg_with = stats.mean(present_values)
        avg_without = stats.mean(without_label[label])
        rows.append({
            "label": label, "count": len(present_values),
            "average_with": round(avg_with, 2) if avg_with is not None else None,
            "average_without": (round(avg_without, 2)
                                if avg_without is not None else None),
            "delta": (round(avg_with - avg_without, 2)
                      if avg_with is not None and avg_without is not None
                      else None),
            "overall_average": round(overall, 2) if overall is not None else None,
        })
    rows.sort(key=lambda r: (r["delta"] is None, -(r["delta"] or 0)))
    return rows


def top_labels(entries: list[JournalEntry], kind: str = "tags",
               limit: int = 10) -> list[dict]:
    if kind not in {"activities", "tags", "gratitude"}:
        raise ValidationError({"kind": ["must be activities, tags or gratitude"]})
    counts: dict[str, int] = defaultdict(int)
    for entry in entries:
        for label in getattr(entry, kind):
            counts[label] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"label": label, "count": count} for label, count in ranked[:limit]]


def insights(entries: list[JournalEntry]) -> list[str]:
    """Short human-readable observations derived from the data."""
    notes: list[str] = []
    if len(entries) < 7:
        notes.append("Add at least a week of entries to unlock trend insights.")
        return notes
    sleep_mood = correlation(entries, "sleep_hours", "mood", lag_days=0)
    if sleep_mood["pearson"] is not None and abs(sleep_mood["pearson"]) >= 0.3:
        notes.append(
            f"Sleep and same-day mood show a {sleep_mood['strength']} "
            f"correlation (r={sleep_mood['pearson']}).")
    trend = trend_series(entries, "mood")
    notes.append(f"Mood trend is {trend['direction']} "
                 f"(slope {trend['regression']['slope']} per entry).")
    impacts = label_impact(entries, "activities", "mood", min_count=3)
    positive = [row for row in impacts if (row["delta"] or 0) >= 0.5]
    if positive:
        top = positive[0]
        notes.append(f"Days with '{top['label']}' average {top['delta']} "
                     f"higher mood than days without it.")
    pattern = weekday_pattern(entries, "mood")
    scored = [row for row in pattern if row["average"] is not None]
    if scored:
        best = max(scored, key=lambda r: r["average"])
        notes.append(f"{best['weekday']} is your highest-mood weekday "
                     f"on average ({best['average']}).")
    notes.append(f"Journaling consistency is {consistency(entries):.0%} "
                 f"with a longest streak of {longest_streak(entries)} days.")
    return notes
