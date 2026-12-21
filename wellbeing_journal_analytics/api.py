"""API-like facade: a REST-shaped resource model, in-process.

``WellbeingAPI`` mirrors what an HTTP API would expose — resources
(entries, goals, habits, check-ins, reminders), analytics endpoints and
report/export endpoints — but returns plain dicts and raises typed errors.
Wrap it in any web framework, or use it directly from scripts/notebooks.

Every mutating call validates input, updates the store and persists
immediately (for file-backed stores), so state is never half-saved.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import analytics, exporters, importers, reports
from .config import JournalConfig
from .exceptions import DuplicateError, NotFoundError
from .goals import all_goal_progress
from .habits import all_habit_stats, habit_calendar, overall_completion
from .models import Goal, Habit, HabitCheckIn, JournalEntry, ReminderRule
from .reminders import should_nudge, upcoming_reminders
from .search import EntryQuery, query_from_dict, search_entries
from .sentiment import analyze_sentiment, keywords, sentiment_series
from .sleep import sleep_mood_analysis
from .statistics import correlation_strength
from .storage import JsonFileStore, JournalStore, MemoryStore
from .utils import parse_date
from .validation import (validate_check_in, validate_entry, validate_goal,
                         validate_habit, validate_reminder)


class WellbeingAPI:
    """Facade over a journal store.

    ``source`` may be a path (JSON file store), a ``JournalStore``, or
    ``None`` for an in-memory journal.
    """

    def __init__(self, source: str | Path | JournalStore | None = None,
                 config: JournalConfig | None = None):
        if isinstance(source, JournalStore):
            self.store = source
        elif source is None:
            self.store = MemoryStore()
        else:
            self.store = JsonFileStore(source)
        if config is not None:
            self.store.set_config(config)
            self.store.save()

    @property
    def config(self) -> JournalConfig:
        return self.store.config

    # -- entries -----------------------------------------------------------
    def create_entry(self, data: dict[str, Any],
                     replace: bool = False) -> dict[str, Any]:
        cleaned = validate_entry(data, self.config)
        entries = self.store.entries()
        existing = next((e for e in entries if e.date == cleaned["date"]),
                        None)
        if existing is not None and not replace:
            raise DuplicateError(
                f"an entry already exists for {cleaned['date']}; "
                "pass replace=True to overwrite it")
        entry = JournalEntry(**cleaned)
        if existing is not None:
            entry.id = existing.id
            entries = [e for e in entries if e.date != cleaned["date"]]
        entries.append(entry)
        self.store.replace_collection("entries", entries)
        self.store.save()
        return entry.to_dict()

    def get_entry(self, entry_date: str) -> dict[str, Any]:
        target = parse_date(entry_date).isoformat()
        for entry in self.store.entries():
            if entry.date == target:
                return entry.to_dict()
        raise NotFoundError(f"no entry for {target}")

    def update_entry(self, entry_date: str,
                     changes: dict[str, Any]) -> dict[str, Any]:
        current = self.get_entry(entry_date)
        current.pop("wellbeing_index", None)
        current.pop("id", None)
        merged = {**current, **changes, "date": current["date"]}
        return self.create_entry(merged, replace=True)

    def delete_entry(self, entry_date: str) -> dict[str, Any]:
        target = parse_date(entry_date).isoformat()
        entries = self.store.entries()
        remaining = [e for e in entries if e.date != target]
        if len(remaining) == len(entries):
            raise NotFoundError(f"no entry for {target}")
        self.store.replace_collection("entries", remaining)
        self.store.save()
        return {"deleted": target}

    def list_entries(self, query: dict[str, Any] | EntryQuery | None = None
                     ) -> dict[str, Any]:
        if query is None:
            query = EntryQuery()
        elif isinstance(query, dict):
            query = query_from_dict(query)
        return search_entries(self.store.entries(), query)

    # -- analytics -----------------------------------------------------------
    def summary(self) -> dict[str, Any]:
        return analytics.summary(self.store.entries())

    def field_statistics(self, field: str) -> dict[str, Any]:
        return analytics.field_statistics(self.store.entries(), field)

    def trends(self, field: str = "mood", window: int | None = None
               ) -> dict[str, Any]:
        return analytics.trend_series(
            self.store.entries(), field,
            window or self.config.rolling_window_days)

    def correlation(self, x: str, y: str, lag_days: int = 0) -> dict[str, Any]:
        return analytics.correlation(self.store.entries(), x, y, lag_days)

    def correlation_matrix(self) -> dict[str, Any]:
        return analytics.correlation_matrix(self.store.entries())

    def weekday_pattern(self, field: str = "mood") -> list[dict]:
        return analytics.weekday_pattern(self.store.entries(), field)

    def period_averages(self, field: str = "mood",
                        period: str = "monthly") -> list[dict]:
        return analytics.period_averages(self.store.entries(), field, period)

    def label_impact(self, kind: str = "activities", field: str = "mood",
                     min_count: int = 2) -> list[dict]:
        return analytics.label_impact(self.store.entries(), kind, field,
                                      min_count)

    def top_labels(self, kind: str = "tags", limit: int = 10) -> list[dict]:
        return analytics.top_labels(self.store.entries(), kind, limit)

    def insights(self) -> list[str]:
        return analytics.insights(self.store.entries())

    def missing_days(self) -> list[str]:
        return analytics.missing_days(self.store.entries())

    # -- sentiment -----------------------------------------------------------
    def sentiment(self, text: str) -> dict[str, Any]:
        return analyze_sentiment(text)

    def sentiment_trend(self) -> list[dict]:
        return sentiment_series(self.store.entries())

    def keywords(self, limit: int = 15) -> list[dict]:
        return keywords([e.notes for e in self.store.entries()], limit)

    # -- sleep ---------------------------------------------------------------
    def sleep_analysis(self) -> dict[str, Any]:
        return sleep_mood_analysis(self.store.entries(),
                                   self.config.sleep_target_hours)

    # -- habits ---------------------------------------------------------------
    def create_habit(self, data: dict[str, Any]) -> dict[str, Any]:
        cleaned = validate_habit(data)
        habits = self.store.habits()
        if any(h.name.lower() == cleaned["name"].lower() for h in habits):
            raise DuplicateError(f"habit {cleaned['name']!r} already exists")
        habit = Habit(**cleaned)
        habits.append(habit)
        self.store.replace_collection("habits", habits)
        self.store.save()
        return habit.to_dict()

    def list_habits(self) -> list[dict]:
        return [h.to_dict() for h in self.store.habits()]

    def delete_habit(self, name: str) -> dict[str, Any]:
        habits = self.store.habits()
        remaining = [h for h in habits if h.name.lower() != name.lower()]
        if len(remaining) == len(habits):
            raise NotFoundError(f"no habit named {name!r}")
        check_ins = [c for c in self.store.check_ins()
                     if c.habit.lower() != name.lower()]
        self.store.replace_collection("habits", remaining)
        self.store.replace_collection("check_ins", check_ins)
        self.store.save()
        return {"deleted": name}

    def check_in(self, data: dict[str, Any]) -> dict[str, Any]:
        cleaned = validate_check_in(data)
        habits = self.store.habits()
        match = next((h for h in habits
                      if h.name.lower() == cleaned["habit"].lower()), None)
        if match is None:
            raise NotFoundError(f"no habit named {cleaned['habit']!r}")
        cleaned["habit"] = match.name
        check_ins = [c for c in self.store.check_ins()
                     if not (c.habit.lower() == match.name.lower()
                             and c.date == cleaned["date"])]
        record = HabitCheckIn(**cleaned)
        check_ins.append(record)
        self.store.replace_collection("check_ins", check_ins)
        self.store.save()
        return record.to_dict()

    def habit_stats(self, today: date | None = None) -> list[dict]:
        return all_habit_stats(self.store.habits(), self.store.check_ins(),
                               today=today)

    def habit_calendar(self, name: str, year: int, month: int) -> list[dict]:
        habit = next((h for h in self.store.habits()
                      if h.name.lower() == name.lower()), None)
        if habit is None:
            raise NotFoundError(f"no habit named {name!r}")
        return habit_calendar(habit, self.store.check_ins(), year, month)

    def habit_overview(self, today: date | None = None) -> dict[str, Any]:
        return overall_completion(self.store.habits(),
                                  self.store.check_ins(), today=today)

    # -- goals -----------------------------------------------------------------
    def create_goal(self, data: dict[str, Any]) -> dict[str, Any]:
        cleaned = validate_goal(data)
        if cleaned.get("start_date") is None:
            cleaned["start_date"] = date.today().isoformat()
        goal = Goal(**cleaned)
        goals = self.store.goals()
        goals.append(goal)
        self.store.replace_collection("goals", goals)
        self.store.save()
        return goal.to_dict()

    def list_goals(self) -> list[dict]:
        return [g.to_dict() for g in self.store.goals()]

    def delete_goal(self, goal_id: str) -> dict[str, Any]:
        goals = self.store.goals()
        remaining = [g for g in goals if g.id != goal_id]
        if len(remaining) == len(goals):
            raise NotFoundError(f"no goal with id {goal_id!r}")
        self.store.replace_collection("goals", remaining)
        self.store.save()
        return {"deleted": goal_id}

    def goal_progress(self, today: date | None = None) -> list[dict]:
        return all_goal_progress(self.store.goals(), self.store.entries(),
                                 self.store.habits(),
                                 self.store.check_ins(), today=today)

    # -- reminders ---------------------------------------------------------------
    def create_reminder(self, data: dict[str, Any]) -> dict[str, Any]:
        cleaned = validate_reminder(data)
        rule = ReminderRule(**cleaned)
        rules = self.store.reminders()
        rules.append(rule)
        self.store.replace_collection("reminders", rules)
        self.store.save()
        return rule.to_dict()

    def list_reminders(self) -> list[dict]:
        return [r.to_dict() for r in self.store.reminders()]

    def upcoming_reminders(self, count: int = 5,
                           now: datetime | None = None) -> list[dict]:
        return upcoming_reminders(self.store.reminders(),
                                  now or datetime.now(), count)

    def nudge(self, today: date | None = None) -> dict[str, Any]:
        days = {e.day for e in self.store.entries()}
        return should_nudge(days, today or date.today())

    # -- reports / import / export ---------------------------------------------
    def report(self, period: str = "monthly", format: str = "markdown",
               reference: str | None = None) -> dict[str, Any]:
        built = reports.build_report(
            self.store.entries(), period=period,
            reference=reports.parse_reference(reference),
            habits=self.store.habits(), check_ins=self.store.check_ins(),
            goals=self.store.goals(),
            sleep_target_hours=self.config.sleep_target_hours)
        return {"period": period, "format": format,
                "data": built,
                "content": reports.render_report(built, format)}

    def export(self, format: str = "json") -> dict[str, Any]:
        content = exporters.export_entries(self.store.entries(), format)
        return {"format": format, "content": content,
                "entries": len(self.store.entries())}

    def import_data(self, text: str, format: str,
                    replace: bool = False) -> dict[str, Any]:
        result = importers.import_entries(text, format, self.config)
        created = skipped = 0
        for cleaned in result["imported"]:
            try:
                self.create_entry(cleaned, replace=replace)
                created += 1
            except DuplicateError:
                skipped += 1
        return {"created": created, "skipped_duplicates": skipped,
                "errors": result["errors"],
                "error_count": result["error_count"]}

    # -- meta ---------------------------------------------------------------------
    def health(self) -> dict[str, Any]:
        entries = self.store.entries()
        return {"status": "ok", "entries": len(entries),
                "goals": len(self.store.goals()),
                "habits": len(self.store.habits()),
                "check_ins": len(self.store.check_ins()),
                "reminders": len(self.store.reminders()),
                "correlation_strength_example": correlation_strength(0.5)}
