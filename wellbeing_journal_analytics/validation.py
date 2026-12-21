"""Field-level validation for every record type.

Validators collect *all* problems before raising, so a caller fixing a
payload sees every issue at once.  Each validator returns a cleaned dict
(normalized labels, parsed dates as ISO strings, coerced numbers).
"""
from __future__ import annotations

from typing import Any

from .config import JournalConfig
from .exceptions import ValidationError
from .utils import dedupe_preserving_order, normalize_label, parse_date, parse_time_of_day

SCORE_FIELDS = ("mood", "energy", "stress", "sleep_quality", "focus", "social")
GOAL_METRICS = ("mood", "energy", "stress", "sleep_hours", "sleep_quality",
                "entries", "habit_completion", "custom")
GOAL_DIRECTIONS = ("at_least", "at_most")
HABIT_CADENCES = ("daily", "weekdays", "weekends", "weekly")
REMINDER_KINDS = ("daily", "weekdays", "interval")


class _Collector:
    def __init__(self) -> None:
        self.errors: dict[str, list[str]] = {}

    def add(self, field: str, message: str) -> None:
        self.errors.setdefault(field, []).append(message)

    def raise_if_any(self) -> None:
        if self.errors:
            raise ValidationError(self.errors)


def _score(c: _Collector, data: dict, field: str, cfg: JournalConfig,
           required: bool) -> float | None:
    value = data.get(field)
    if value is None:
        if required:
            c.add(field, "is required")
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        c.add(field, "must be a number")
        return None
    if not (cfg.score_min <= value <= cfg.score_max):
        c.add(field, f"must be between {cfg.score_min} and {cfg.score_max}")
        return None
    return float(value)


def _labels(c: _Collector, data: dict, field: str, limit: int) -> list[str]:
    raw = data.get(field, [])
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = [part for part in raw.split(",") if part.strip()]
    if not isinstance(raw, (list, tuple)):
        c.add(field, "must be a list of strings")
        return []
    cleaned: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            c.add(field, "every item must be a string")
            continue
        label = normalize_label(item)
        if label:
            if len(label) > 60:
                c.add(field, f"label {label[:20]!r}... exceeds 60 characters")
            cleaned.append(label)
    cleaned = dedupe_preserving_order(cleaned)
    if len(cleaned) > limit:
        c.add(field, f"at most {limit} items allowed")
    return cleaned


def _text(c: _Collector, data: dict, field: str, limit: int,
          required: bool = False) -> str:
    value = data.get(field, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        c.add(field, "must be a string")
        return ""
    value = value.strip()
    if required and not value:
        c.add(field, "is required")
    if len(value) > limit:
        c.add(field, f"must be at most {limit} characters")
    return value


def validate_entry(data: dict[str, Any], cfg: JournalConfig | None = None) -> dict[str, Any]:
    """Validate + clean a journal entry payload. Returns a cleaned dict."""
    cfg = cfg or JournalConfig()
    if not isinstance(data, dict):
        raise ValidationError({"_": ["entry must be an object"]})
    c = _Collector()
    cleaned: dict[str, Any] = {}

    raw_date = data.get("date")
    if raw_date is None:
        c.add("date", "is required")
    else:
        try:
            cleaned["date"] = parse_date(raw_date).isoformat()
        except ValueError as exc:
            c.add("date", str(exc))

    for field in SCORE_FIELDS:
        cleaned[field] = _score(c, data, field, cfg, required=(field == "mood"))

    sleep_hours = data.get("sleep_hours")
    if sleep_hours is not None:
        if isinstance(sleep_hours, bool) or not isinstance(sleep_hours, (int, float)):
            c.add("sleep_hours", "must be a number")
        elif not (0 <= sleep_hours <= 24):
            c.add("sleep_hours", "must be between 0 and 24")
        else:
            cleaned["sleep_hours"] = float(sleep_hours)
    else:
        cleaned["sleep_hours"] = None

    for time_field in ("bedtime", "wake_time"):
        value = data.get(time_field)
        if value:
            try:
                hour, minute = parse_time_of_day(str(value))
                cleaned[time_field] = f"{hour:02d}:{minute:02d}"
            except ValueError as exc:
                c.add(time_field, str(exc))
                cleaned[time_field] = None
        else:
            cleaned[time_field] = None

    cleaned["activities"] = _labels(c, data, "activities", cfg.max_activities_per_entry)
    cleaned["tags"] = _labels(c, data, "tags", cfg.max_tags_per_entry)
    cleaned["gratitude"] = _labels(c, data, "gratitude", 20)
    cleaned["notes"] = _text(c, data, "notes", cfg.max_notes_chars)
    cleaned["weather"] = _text(c, data, "weather", 60)
    cleaned["location"] = _text(c, data, "location", 120)

    c.raise_if_any()
    return cleaned


def validate_goal(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError({"_": ["goal must be an object"]})
    c = _Collector()
    cleaned: dict[str, Any] = {}
    cleaned["title"] = _text(c, data, "title", 160, required=True)
    metric = str(data.get("metric", "mood")).lower()
    if metric not in GOAL_METRICS:
        c.add("metric", f"must be one of {', '.join(GOAL_METRICS)}")
    cleaned["metric"] = metric
    direction = str(data.get("direction", "at_least")).lower()
    if direction not in GOAL_DIRECTIONS:
        c.add("direction", "must be at_least or at_most")
    cleaned["direction"] = direction
    target = data.get("target")
    if isinstance(target, bool) or not isinstance(target, (int, float)):
        c.add("target", "must be a number")
        target = 0
    cleaned["target"] = float(target)
    for field in ("start_date", "deadline"):
        value = data.get(field)
        if value is None:
            if field == "deadline":
                c.add(field, "is required")
            cleaned[field] = None
        else:
            try:
                cleaned[field] = parse_date(value).isoformat()
            except ValueError as exc:
                c.add(field, str(exc))
    if cleaned.get("start_date") and cleaned.get("deadline"):
        if cleaned["deadline"] < cleaned["start_date"]:
            c.add("deadline", "must not be before start_date")
    cleaned["description"] = _text(c, data, "description", 1000)
    c.raise_if_any()
    return cleaned


def validate_habit(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError({"_": ["habit must be an object"]})
    c = _Collector()
    cleaned: dict[str, Any] = {}
    cleaned["name"] = _text(c, data, "name", 120, required=True)
    cadence = str(data.get("cadence", "daily")).lower()
    if cadence not in HABIT_CADENCES:
        c.add("cadence", f"must be one of {', '.join(HABIT_CADENCES)}")
    cleaned["cadence"] = cadence
    target = data.get("target_per_week", 7)
    if isinstance(target, bool) or not isinstance(target, int) or not (1 <= target <= 7):
        c.add("target_per_week", "must be an integer between 1 and 7")
        target = 7
    cleaned["target_per_week"] = target
    cleaned["description"] = _text(c, data, "description", 1000)
    c.raise_if_any()
    return cleaned


def validate_check_in(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError({"_": ["check-in must be an object"]})
    c = _Collector()
    cleaned: dict[str, Any] = {}
    cleaned["habit"] = _text(c, data, "habit", 120, required=True)
    try:
        cleaned["date"] = parse_date(data.get("date")).isoformat()  # type: ignore[arg-type]
    except (ValueError, TypeError) as exc:
        c.add("date", str(exc) if str(exc) else "is required")
    done = data.get("done", True)
    if not isinstance(done, bool):
        c.add("done", "must be true or false")
        done = bool(done)
    cleaned["done"] = done
    cleaned["note"] = _text(c, data, "note", 500)
    c.raise_if_any()
    return cleaned


def validate_reminder(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError({"_": ["reminder must be an object"]})
    c = _Collector()
    cleaned: dict[str, Any] = {}
    kind = str(data.get("kind", "daily")).lower()
    if kind not in REMINDER_KINDS:
        c.add("kind", f"must be one of {', '.join(REMINDER_KINDS)}")
    cleaned["kind"] = kind
    try:
        hour, minute = parse_time_of_day(str(data.get("time", "20:00")))
        cleaned["time"] = f"{hour:02d}:{minute:02d}"
    except ValueError as exc:
        c.add("time", str(exc))
    interval = data.get("interval_days", 1)
    if isinstance(interval, bool) or not isinstance(interval, int) or interval < 1:
        c.add("interval_days", "must be a positive integer")
        interval = 1
    cleaned["interval_days"] = interval
    cleaned["label"] = _text(c, data, "label", 120) or "Journal reminder"
    c.raise_if_any()
    return cleaned
