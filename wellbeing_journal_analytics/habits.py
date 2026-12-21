"""Habits subsystem: definitions, check-ins, streaks and strength.

Habit strength uses an exponential-decay model (popularised by loop-style
trackers): each due day moves strength toward 1 when done and toward 0
when missed, so recent behaviour matters more than ancient history and a
single missed day does not destroy a long-built habit.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .models import Habit, HabitCheckIn
from .utils import date_range

DECAY = 0.92  # per due day


def _done_days(check_ins: list[HabitCheckIn], habit_name: str) -> set[date]:
    return {c.day for c in check_ins
            if c.habit.lower() == habit_name.lower() and c.done}


def _recorded_days(check_ins: list[HabitCheckIn], habit_name: str) -> set[date]:
    return {c.day for c in check_ins if c.habit.lower() == habit_name.lower()}


def habit_stats(habit: Habit, check_ins: list[HabitCheckIn],
                today: date | None = None,
                window_days: int = 30) -> dict[str, Any]:
    """Completion, streaks and strength for one habit."""
    today = today or date.today()
    done = _done_days(check_ins, habit.name)
    recorded = _recorded_days(check_ins, habit.name)
    start = min(recorded) if recorded else today
    due_days = [d for d in date_range(start, today) if habit.is_due_on(d)]
    due_done = [d for d in due_days if d in done]
    completion = (round(len(due_done) / len(due_days), 4) if due_days else 0.0)

    window_start = today - timedelta(days=window_days - 1)
    window_due = [d for d in due_days if d >= window_start]
    window_done = [d for d in window_due if d in done]
    window_completion = (round(len(window_done) / len(window_due), 4)
                         if window_due else 0.0)

    # Streaks over due days only (a weekends-off habit is not broken by
    # Saturday).  Today not yet done does not break the current streak.
    current = 0
    for day in reversed(due_days):
        if day == today and day not in done:
            continue
        if day in done:
            current += 1
        else:
            break
    longest = run = 0
    for day in due_days:
        run = run + 1 if day in done else 0
        longest = max(longest, run)

    strength = 0.0
    for day in due_days:
        target = 1.0 if day in done else 0.0
        strength = strength * DECAY + target * (1 - DECAY)

    # This ISO week's progress against target_per_week.
    week_start = today - timedelta(days=today.weekday())
    week_done = len([d for d in done if week_start <= d <= today])

    return {
        "habit": habit.name,
        "cadence": habit.cadence,
        "target_per_week": habit.target_per_week,
        "due_days": len(due_days),
        "completed_days": len(due_done),
        "completion_rate": completion,
        f"completion_last_{window_days}d": window_completion,
        "current_streak": current,
        "longest_streak": longest,
        "strength": round(strength, 4),
        "this_week_completed": week_done,
        "this_week_remaining": max(0, habit.target_per_week - week_done),
        "due_today": habit.is_due_on(today),
        "done_today": today in done,
        "last_completed": max(done).isoformat() if done else None,
    }


def all_habit_stats(habits: list[Habit], check_ins: list[HabitCheckIn],
                    today: date | None = None) -> list[dict[str, Any]]:
    return [habit_stats(h, check_ins, today=today)
            for h in habits if not h.archived]


def habit_calendar(habit: Habit, check_ins: list[HabitCheckIn],
                   year: int, month: int) -> list[dict[str, Any]]:
    """Day-by-day status grid for one calendar month."""
    done = _done_days(check_ins, habit.name)
    recorded = _recorded_days(check_ins, habit.name)
    first = date(year, month, 1)
    next_month = date(year + (month == 12), (month % 12) + 1, 1)
    rows = []
    for day in date_range(first, next_month - timedelta(days=1)):
        rows.append({
            "date": day.isoformat(),
            "weekday": day.strftime("%a"),
            "due": habit.is_due_on(day),
            "status": ("done" if day in done else
                       "missed" if day in recorded else "none"),
        })
    return rows


def overall_completion(habits: list[Habit], check_ins: list[HabitCheckIn],
                       today: date | None = None) -> dict[str, Any]:
    stats_rows = all_habit_stats(habits, check_ins, today=today)
    if not stats_rows:
        return {"habits": 0, "average_completion": None,
                "average_strength": None, "due_today": 0, "done_today": 0}
    return {
        "habits": len(stats_rows),
        "average_completion": round(
            sum(r["completion_rate"] for r in stats_rows) / len(stats_rows), 4),
        "average_strength": round(
            sum(r["strength"] for r in stats_rows) / len(stats_rows), 4),
        "due_today": sum(1 for r in stats_rows if r["due_today"]),
        "done_today": sum(1 for r in stats_rows if r["done_today"]),
    }
