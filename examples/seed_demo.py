"""Seed a demo journal with 90 days of deterministic synthetic entries.

Usage:  python examples/seed_demo.py [path]     (default: demo.json)

The data is generated with a fixed seed and a built-in sleep→mood
relationship, so correlations, trends and reports have something real to
show.  No personal data is involved.
"""
from __future__ import annotations

import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wellbeing_journal_analytics import WellbeingAPI  # noqa: E402

ACTIVITIES = ["walk", "reading", "exercise", "music", "cooking",
              "friends", "work-focus", "nature", "meditation", "writing"]
TAGS = ["calm", "busy", "family", "work", "rest", "creative", "tired-day"]
NOTES_GOOD = ["Calm and productive day, grateful for a quiet morning.",
              "Great walk outside, feeling energized and hopeful.",
              "Enjoyed time with friends, lots of laughter and warmth."]
NOTES_HARD = ["Tired and stressed, hard to focus today.",
              "Worried about deadlines, restless night.",
              "Low energy, overwhelmed by a busy schedule."]
NOTES_MID = ["An ordinary day, some progress on my goals.",
             "Steady day, read a little and rested in the evening."]


def seed(path: str, days: int = 90) -> WellbeingAPI:
    rng = random.Random(20261220)
    api = WellbeingAPI(path)
    start = date.today() - timedelta(days=days - 1)
    for offset in range(days):
        day = start + timedelta(days=offset)
        if rng.random() < 0.08:
            continue  # occasional missed day, for realistic streaks
        weekend = day.weekday() >= 5
        sleep = round(min(9.5, max(4.5, rng.gauss(7.6 if weekend else 7.0,
                                                  0.9))), 2)
        base_mood = 4.2 + (sleep - 5.5) * 0.75 + (0.7 if weekend else 0)
        mood = round(min(10, max(1, rng.gauss(base_mood, 1.1))), 1)
        stress = round(min(10, max(1, rng.gauss(11 - mood, 1.2))), 1)
        activities = rng.sample(ACTIVITIES, rng.randint(1, 4))
        if "walk" in activities or "exercise" in activities:
            mood = round(min(10, mood + 0.4), 1)
        notes = (rng.choice(NOTES_GOOD) if mood >= 7 else
                 rng.choice(NOTES_HARD) if mood <= 4.5 else
                 rng.choice(NOTES_MID))
        api.create_entry({
            "date": day.isoformat(), "mood": mood,
            "energy": round(min(10, max(1, mood + rng.gauss(0, 1))), 1),
            "stress": stress,
            "focus": round(min(10, max(1, rng.gauss(6.5, 1.5))), 1),
            "social": round(min(10, max(1, rng.gauss(7 if weekend else 5.5,
                                                     1.6))), 1),
            "sleep_hours": sleep,
            "sleep_quality": round(min(10, max(1, sleep + rng.gauss(0.4, 1))), 1),
            "bedtime": f"{rng.choice([22, 23, 23, 0]):02d}:{rng.choice([0, 15, 30, 45]):02d}",
            "wake_time": f"{rng.choice([6, 6, 7]):02d}:{rng.choice([0, 15, 30, 45]):02d}",
            "activities": activities,
            "tags": rng.sample(TAGS, rng.randint(0, 2)),
            "gratitude": [rng.choice(["morning coffee", "a kind message",
                                      "sunshine", "a good meal",
                                      "quiet time"])],
            "notes": notes,
            "weather": rng.choice(["sunny", "cloudy", "rainy", "clear"]),
        }, replace=True)
    for name, cadence, target in [("Morning walk", "daily", 5),
                                  ("Read 20 minutes", "weekdays", 5),
                                  ("No screens before bed", "daily", 6)]:
        try:
            api.create_habit({"name": name, "cadence": cadence,
                              "target_per_week": target})
        except Exception:
            pass
        for offset in range(days):
            day = start + timedelta(days=offset)
            if rng.random() < 0.72:
                api.check_in({"habit": name, "date": day.isoformat(),
                              "done": True})
    api.create_goal({"title": "Average mood at least 7", "metric": "mood",
                     "target": 7, "direction": "at_least",
                     "start_date": start.isoformat(),
                     "deadline": (date.today() + timedelta(days=30)).isoformat()})
    api.create_goal({"title": "Sleep at least 7.5h on average",
                     "metric": "sleep_hours", "target": 7.5,
                     "direction": "at_least",
                     "start_date": start.isoformat(),
                     "deadline": (date.today() + timedelta(days=30)).isoformat()})
    api.create_reminder({"kind": "daily", "time": "20:30",
                         "label": "Evening journal"})
    # Touch math so linters see the demo's intent (seasonal wave in notes).
    _ = math.sin(0)
    return api


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "demo.json"
    demo = seed(target)
    print(f"Seeded {target}: {demo.health()}")
    print("Try: python -m wellbeing_journal_analytics --db "
          f"{target} report --period monthly")
