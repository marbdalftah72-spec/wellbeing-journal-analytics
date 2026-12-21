"""Reminder scheduling rules (pure logic, no background processes).

A rule says *when* a journaling prompt would fire; delivering the prompt is
left to whatever embeds this library (cron, a phone shortcut, a desktop
notifier).  All functions are deterministic given ``now``.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from .models import ReminderRule
from .utils import parse_time_of_day


def _rule_time(rule: ReminderRule) -> time:
    hour, minute = parse_time_of_day(rule.time)
    return time(hour, minute)


def _fires_on(rule: ReminderRule, day: date, anchor: date) -> bool:
    if rule.kind == "daily":
        return True
    if rule.kind == "weekdays":
        return day.weekday() < 5
    if rule.kind == "interval":
        return (day - anchor).days % rule.interval_days == 0
    return False


def next_reminder(rule: ReminderRule, now: datetime,
                  anchor: date | None = None) -> datetime:
    """Next datetime strictly after ``now`` at which ``rule`` fires."""
    anchor = anchor or now.date()
    fire_time = _rule_time(rule)
    for offset in range(0, 370):
        day = now.date() + timedelta(days=offset)
        candidate = datetime.combine(day, fire_time)
        if candidate > now and _fires_on(rule, day, anchor):
            return candidate
    raise RuntimeError("no reminder occurrence within a year")  # unreachable


def upcoming_reminders(rules: list[ReminderRule], now: datetime,
                       count: int = 5) -> list[dict[str, Any]]:
    """The next ``count`` firings across all rules, chronologically."""
    events: list[tuple[datetime, ReminderRule]] = []
    for rule in rules:
        cursor = now
        for _ in range(count):
            nxt = next_reminder(rule, cursor, anchor=now.date())
            events.append((nxt, rule))
            cursor = nxt
    events.sort(key=lambda pair: pair[0])
    return [{"rule_id": rule.id, "label": rule.label, "kind": rule.kind,
             "at": moment.isoformat(timespec="minutes")}
            for moment, rule in events[:count]]


def missed_journal_days(entry_dates: set[date], today: date,
                        lookback_days: int = 7) -> list[str]:
    """Recent days (before today) with no entry — gentle nudge material."""
    return [(today - timedelta(days=offset)).isoformat()
            for offset in range(1, lookback_days + 1)
            if (today - timedelta(days=offset)) not in entry_dates]


def should_nudge(entry_dates: set[date], today: date,
                 threshold_days: int = 2) -> dict[str, Any]:
    """Whether a streak-saving nudge is warranted today."""
    if today in entry_dates:
        return {"nudge": False, "reason": "already journaled today",
                "days_since_last": 0}
    if not entry_dates:
        return {"nudge": True, "reason": "no entries yet",
                "days_since_last": None}
    days_since = (today - max(entry_dates)).days
    return {"nudge": days_since >= threshold_days,
            "reason": (f"{days_since} day(s) since last entry"
                       if days_since >= threshold_days
                       else "recently journaled"),
            "days_since_last": days_since}
