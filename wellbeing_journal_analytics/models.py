"""Core domain models.

Models are immutable-by-convention dataclasses with ``to_dict`` /
``from_dict`` round-tripping.  Construction from user data should go through
:mod:`wellbeing_journal_analytics.validation` first; ``from_dict`` assumes a
cleaned payload but still tolerates missing optional fields.
"""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from .utils import parse_date


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


@dataclass
class JournalEntry:
    """One day's journal record. ``mood`` is the only required score."""

    date: str
    mood: float
    id: str = field(default_factory=lambda: new_id("entry"))
    energy: float | None = None
    stress: float | None = None
    focus: float | None = None
    social: float | None = None
    sleep_hours: float | None = None
    sleep_quality: float | None = None
    bedtime: str | None = None
    wake_time: str | None = None
    activities: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    gratitude: list[str] = field(default_factory=list)
    notes: str = ""
    weather: str = ""
    location: str = ""

    @property
    def day(self) -> date:
        return parse_date(self.date)

    def score(self, field_name: str) -> float | None:
        value = getattr(self, field_name, None)
        return float(value) if isinstance(value, (int, float)) else None

    def wellbeing_index(self) -> float:
        """Composite 0–100 index from available scores.

        Mood/energy/focus/social/sleep-quality count positively, stress
        counts inversely.  Missing components are skipped and weights are
        renormalized, so a mood-only entry still yields an index.
        """
        parts: list[tuple[float, float]] = [(self.mood, 3.0)]
        for name, weight in (("energy", 1.5), ("focus", 1.0),
                             ("social", 1.0), ("sleep_quality", 1.5)):
            value = self.score(name)
            if value is not None:
                parts.append((value, weight))
        if self.stress is not None:
            parts.append((11.0 - self.stress, 2.0))
        total_weight = sum(w for _, w in parts)
        weighted = sum(v * w for v, w in parts) / total_weight
        return round((weighted - 1.0) / 9.0 * 100.0, 2)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["wellbeing_index"] = self.wellbeing_index()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "JournalEntry":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class Goal:
    title: str
    metric: str
    target: float
    deadline: str
    id: str = field(default_factory=lambda: new_id("goal"))
    direction: str = "at_least"
    start_date: str | None = None
    description: str = ""
    archived: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Goal":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class Habit:
    name: str
    id: str = field(default_factory=lambda: new_id("habit"))
    cadence: str = "daily"
    target_per_week: int = 7
    description: str = ""
    archived: bool = False

    def is_due_on(self, day: date) -> bool:
        if self.cadence == "daily" or self.cadence == "weekly":
            return True
        if self.cadence == "weekdays":
            return day.weekday() < 5
        if self.cadence == "weekends":
            return day.weekday() >= 5
        return True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Habit":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class HabitCheckIn:
    habit: str  # habit name (human key) — ids resolved by the service layer
    date: str
    done: bool = True
    id: str = field(default_factory=lambda: new_id("checkin"))
    note: str = ""

    @property
    def day(self) -> date:
        return parse_date(self.date)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HabitCheckIn":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class SleepRecord:
    """A sleep observation derived from (or supplementing) an entry."""

    date: str
    hours: float
    quality: float | None = None
    bedtime: str | None = None
    wake_time: str | None = None

    @property
    def day(self) -> date:
        return parse_date(self.date)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_entry(cls, entry: JournalEntry) -> "SleepRecord | None":
        if entry.sleep_hours is None:
            return None
        return cls(date=entry.date, hours=entry.sleep_hours,
                   quality=entry.sleep_quality, bedtime=entry.bedtime,
                   wake_time=entry.wake_time)


@dataclass
class ReminderRule:
    kind: str = "daily"
    time: str = "20:00"
    interval_days: int = 1
    label: str = "Journal reminder"
    id: str = field(default_factory=lambda: new_id("reminder"))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReminderRule":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})
