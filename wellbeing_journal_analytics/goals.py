"""Goals subsystem: progress, pace and deadline projection.

A goal targets a metric (average mood, average sleep, entry count, habit
completion, ...) over the window ``[start_date, deadline]``.  Progress is
computed from entries inside that window; pace compares elapsed time with
metric progress so a goal can be classified on-track / at-risk / achieved /
missed before its deadline arrives.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from . import statistics as stats
from .analytics import field_values
from .habits import overall_completion
from .models import Goal, Habit, HabitCheckIn, JournalEntry
from .utils import parse_date

_ENTRY_METRICS = {"mood", "energy", "stress", "sleep_hours", "sleep_quality"}


def _window_entries(goal: Goal, entries: list[JournalEntry]) -> list[JournalEntry]:
    start = parse_date(goal.start_date) if goal.start_date else None
    deadline = parse_date(goal.deadline)
    return [e for e in entries
            if (start is None or e.day >= start) and e.day <= deadline]


def current_value(goal: Goal, entries: list[JournalEntry],
                  habits: list[Habit] | None = None,
                  check_ins: list[HabitCheckIn] | None = None) -> float | None:
    window = _window_entries(goal, entries)
    if goal.metric in _ENTRY_METRICS:
        avg = stats.mean(field_values(window, goal.metric))
        return None if avg is None else round(avg, 2)
    if goal.metric == "entries":
        return float(len(window))
    if goal.metric == "habit_completion":
        result = overall_completion(habits or [], check_ins or [])
        avg = result["average_completion"]
        return None if avg is None else round(avg * 100, 2)
    return None  # custom metrics are tracked manually by the owner


def goal_progress(goal: Goal, entries: list[JournalEntry],
                  habits: list[Habit] | None = None,
                  check_ins: list[HabitCheckIn] | None = None,
                  today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    deadline = parse_date(goal.deadline)
    start = parse_date(goal.start_date) if goal.start_date else (
        entries[0].day if entries else today)
    value = current_value(goal, entries, habits, check_ins)
    days_total = max(1, (deadline - start).days + 1)
    days_elapsed = min(days_total, max(0, (today - start).days + 1))
    days_remaining = max(0, (deadline - today).days)
    time_fraction = round(days_elapsed / days_total, 4)

    achieved = None
    progress_fraction = None
    if value is not None and goal.target != 0:
        if goal.direction == "at_least":
            achieved = value >= goal.target
            progress_fraction = round(min(1.0, value / goal.target), 4) \
                if goal.target > 0 else None
        else:
            achieved = value <= goal.target
            progress_fraction = round(
                min(1.0, goal.target / value), 4) if value > 0 else 1.0

    if goal.archived:
        status = "archived"
    elif achieved:
        status = "achieved"
    elif today > deadline:
        status = "missed"
    elif value is None:
        status = "no data"
    elif progress_fraction is not None and progress_fraction >= time_fraction:
        status = "on track"
    elif progress_fraction is not None and progress_fraction >= time_fraction - 0.2:
        status = "at risk"
    else:
        status = "behind"

    # Required daily pace for count-style goals.
    required_per_day = None
    if goal.metric == "entries" and value is not None and days_remaining > 0:
        required_per_day = round(
            max(0.0, goal.target - value) / days_remaining, 2)

    return {
        "id": goal.id, "title": goal.title, "metric": goal.metric,
        "direction": goal.direction, "target": goal.target,
        "current_value": value, "achieved": achieved, "status": status,
        "progress_fraction": progress_fraction,
        "time_fraction": time_fraction,
        "start_date": start.isoformat(), "deadline": goal.deadline,
        "days_total": days_total, "days_elapsed": days_elapsed,
        "days_remaining": days_remaining,
        "required_per_day": required_per_day,
        "description": goal.description,
    }


def all_goal_progress(goals: list[Goal], entries: list[JournalEntry],
                      habits: list[Habit] | None = None,
                      check_ins: list[HabitCheckIn] | None = None,
                      today: date | None = None) -> list[dict[str, Any]]:
    return [goal_progress(g, entries, habits, check_ins, today=today)
            for g in goals]
