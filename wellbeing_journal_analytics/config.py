"""Configuration for a journal instance.

Configuration is a plain dataclass so it can be constructed in code, loaded
from a dictionary, or built from CLI flags.  All values are validated in
``__post_init__``; invalid combinations raise :class:`ConfigurationError`.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .exceptions import ConfigurationError

SCORE_MIN = 1
SCORE_MAX = 10
MAX_SLEEP_HOURS = 24.0


@dataclass
class JournalConfig:
    """Tunables that affect validation, analytics and reporting."""

    owner_name: str = ""
    score_min: int = SCORE_MIN
    score_max: int = SCORE_MAX
    sleep_target_hours: float = 8.0
    rolling_window_days: int = 7
    streak_grace_days: int = 0
    max_tags_per_entry: int = 20
    max_activities_per_entry: int = 30
    max_notes_chars: int = 20000
    week_starts_on_monday: bool = True
    default_report_format: str = "markdown"
    keep_backups: int = 3
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        problems: list[str] = []
        if self.score_min >= self.score_max:
            problems.append("score_min must be smaller than score_max")
        if not (0 < self.sleep_target_hours <= MAX_SLEEP_HOURS):
            problems.append("sleep_target_hours must be within (0, 24]")
        if self.rolling_window_days < 1:
            problems.append("rolling_window_days must be >= 1")
        if self.streak_grace_days < 0:
            problems.append("streak_grace_days must be >= 0")
        if self.max_tags_per_entry < 0 or self.max_activities_per_entry < 0:
            problems.append("per-entry limits must be >= 0")
        if self.max_notes_chars < 100:
            problems.append("max_notes_chars must be >= 100")
        if self.default_report_format not in {"markdown", "text", "csv", "html"}:
            problems.append("default_report_format must be markdown/text/csv/html")
        if self.keep_backups < 0:
            problems.append("keep_backups must be >= 0")
        if problems:
            raise ConfigurationError("; ".join(problems))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "JournalConfig":
        if not data:
            return cls()
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        filtered = {k: v for k, v in data.items() if k in known}
        unknown = set(data) - known
        if unknown:
            filtered.setdefault("extra", {}).update(
                {k: data[k] for k in sorted(unknown)}
            )
        return cls(**filtered)
