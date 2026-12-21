"""Sleep subsystem: debt, regularity, quality trends and lag analysis."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from . import statistics as stats
from .analytics import correlation
from .models import JournalEntry, SleepRecord
from .utils import minutes_since_midnight


def sleep_records(entries: list[JournalEntry]) -> list[SleepRecord]:
    records = [SleepRecord.from_entry(e) for e in entries]
    return [r for r in records if r is not None]


def sleep_summary(entries: list[JournalEntry],
                  target_hours: float = 8.0) -> dict[str, Any]:
    records = sleep_records(entries)
    if not records:
        return {"nights": 0, "average_hours": None, "average_quality": None,
                "target_hours": target_hours, "nights_at_target": 0,
                "sleep_debt_hours": 0.0, "shortest": None, "longest": None}
    hours = [r.hours for r in records]
    qualities = [r.quality for r in records]
    debt = sum(max(0.0, target_hours - h) for h in hours)
    shortest = min(records, key=lambda r: r.hours)
    longest = max(records, key=lambda r: r.hours)
    return {
        "nights": len(records),
        "average_hours": round(stats.mean(hours), 2),
        "median_hours": round(stats.median(hours), 2),
        "stdev_hours": round(stats.stdev(hours), 2),
        "average_quality": (round(stats.mean(qualities), 2)
                            if stats.mean(qualities) is not None else None),
        "target_hours": target_hours,
        "nights_at_target": sum(1 for h in hours if h >= target_hours),
        "pct_at_target": round(
            sum(1 for h in hours if h >= target_hours) / len(hours), 4),
        "sleep_debt_hours": round(debt, 2),
        "average_debt_per_night": round(debt / len(records), 2),
        "shortest": {"date": shortest.date, "hours": shortest.hours},
        "longest": {"date": longest.date, "hours": longest.hours},
    }


def _circular_minutes(values: list[int]) -> dict[str, Any]:
    """Mean/stdev for times of day, handling the midnight wrap.

    Bedtimes cluster around midnight, where a naive average of 23:50 and
    00:10 gives noon.  Times before noon are shifted +24h before averaging.
    """
    if not values:
        return {"average": None, "stdev_minutes": None, "count": 0}
    shifted = [v + 1440 if v < 720 else v for v in values]
    avg = stats.mean(shifted)
    avg_minutes = int(round(avg)) % 1440
    return {
        "average": f"{avg_minutes // 60:02d}:{avg_minutes % 60:02d}",
        "stdev_minutes": round(stats.stdev(shifted), 1),
        "count": len(values),
    }


def sleep_regularity(entries: list[JournalEntry]) -> dict[str, Any]:
    """Bedtime / wake-time consistency; lower stdev = more regular."""
    bedtimes = [minutes_since_midnight(e.bedtime)
                for e in entries if e.bedtime]
    wake_times = [minutes_since_midnight(e.wake_time)
                  for e in entries if e.wake_time]
    bed = _circular_minutes(bedtimes)
    wake = _circular_minutes(wake_times)
    score = None
    deviations = [d["stdev_minutes"] for d in (bed, wake)
                  if d["stdev_minutes"] is not None]
    if deviations:
        # 0 min deviation -> 100; 120+ min -> 0.
        score = round(max(0.0, 100.0 - (sum(deviations) / len(deviations))
                          / 1.2), 1)
    return {"bedtime": bed, "wake_time": wake, "regularity_score": score}


def sleep_buckets(entries: list[JournalEntry]) -> list[dict[str, Any]]:
    """Average next-day mood grouped by sleep-duration bucket."""
    by_date = {e.day: e for e in entries}
    buckets = {"<6h": [], "6-7h": [], "7-8h": [], "8-9h": [], "9h+": []}
    same_day: dict[str, list[float]] = {k: [] for k in buckets}
    for entry in entries:
        if entry.sleep_hours is None:
            continue
        h = entry.sleep_hours
        key = ("<6h" if h < 6 else "6-7h" if h < 7 else "7-8h" if h < 8
               else "8-9h" if h < 9 else "9h+")
        same_day[key].append(entry.mood)
        nxt = by_date.get(entry.day + timedelta(days=1))
        if nxt is not None:
            buckets[key].append(nxt.mood)
    return [{
        "bucket": key,
        "nights": len(same_day[key]),
        "same_day_mood": (round(stats.mean(same_day[key]), 2)
                          if same_day[key] else None),
        "next_day_mood": (round(stats.mean(buckets[key]), 2)
                          if buckets[key] else None),
    } for key in buckets]


def sleep_mood_analysis(entries: list[JournalEntry],
                        target_hours: float = 8.0) -> dict[str, Any]:
    """Full sleep report: summary, regularity, buckets, correlations."""
    return {
        "summary": sleep_summary(entries, target_hours),
        "regularity": sleep_regularity(entries),
        "buckets": sleep_buckets(entries),
        "sleep_vs_same_day_mood": correlation(entries, "sleep_hours", "mood"),
        "sleep_vs_next_day_mood": correlation(
            entries, "sleep_hours", "mood", lag_days=1),
        "quality_vs_mood": correlation(entries, "sleep_quality", "mood"),
        "sleep_vs_energy": correlation(entries, "sleep_hours", "energy"),
        "sleep_vs_stress": correlation(entries, "sleep_hours", "stress"),
    }
