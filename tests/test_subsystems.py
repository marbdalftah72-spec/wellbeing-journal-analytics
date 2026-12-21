import unittest
from datetime import date, datetime, timedelta

from wellbeing_journal_analytics import WellbeingAPI
from wellbeing_journal_analytics.exceptions import DuplicateError, NotFoundError
from wellbeing_journal_analytics.models import ReminderRule
from wellbeing_journal_analytics.reminders import (missed_journal_days,
                                                   next_reminder,
                                                   should_nudge)


def api_with_entries(days=14, mood=7.0, sleep=7.0):
    api = WellbeingAPI()
    start = date(2026, 12, 1)
    for i in range(days):
        api.create_entry({
            "date": (start + timedelta(days=i)).isoformat(), "mood": mood,
            "energy": 6, "stress": 4, "sleep_hours": sleep,
            "sleep_quality": 7, "bedtime": "23:30", "wake_time": "06:30",
            "activities": ["walk"], "notes": "Calm day",
        })
    return api


class HabitTests(unittest.TestCase):
    def setUp(self):
        self.api = api_with_entries()
        self.api.create_habit({"name": "Walk", "cadence": "daily",
                               "target_per_week": 5})
        for i in range(10):
            self.api.check_in({"habit": "Walk",
                               "date": (date(2026, 12, 1)
                                        + timedelta(days=i)).isoformat()})

    def test_duplicate_habit_rejected(self):
        with self.assertRaises(DuplicateError):
            self.api.create_habit({"name": "walk"})

    def test_check_in_unknown_habit(self):
        with self.assertRaises(NotFoundError):
            self.api.check_in({"habit": "Nope", "date": "2026-12-01"})

    def test_habit_stats(self):
        stats = self.api.habit_stats(today=date(2026, 12, 10))[0]
        self.assertEqual(stats["completed_days"], 10)
        self.assertEqual(stats["current_streak"], 10)
        self.assertEqual(stats["longest_streak"], 10)
        self.assertGreater(stats["strength"], 0.5)
        self.assertTrue(stats["done_today"])

    def test_habit_calendar_and_overview(self):
        calendar = self.api.habit_calendar("Walk", 2026, 12)
        self.assertEqual(len(calendar), 31)
        self.assertEqual(calendar[0]["status"], "done")
        overview = self.api.habit_overview(today=date(2026, 12, 10))
        self.assertEqual(overview["habits"], 1)

    def test_delete_habit_removes_check_ins(self):
        self.api.delete_habit("Walk")
        self.assertEqual(self.api.health()["check_ins"], 0)
        with self.assertRaises(NotFoundError):
            self.api.delete_habit("Walk")


class SleepTests(unittest.TestCase):
    def test_sleep_analysis(self):
        api = api_with_entries(days=14, sleep=7.0)
        analysis = api.sleep_analysis()
        self.assertEqual(analysis["summary"]["nights"], 14)
        self.assertEqual(analysis["summary"]["average_hours"], 7.0)
        self.assertEqual(analysis["summary"]["sleep_debt_hours"], 14.0)
        self.assertEqual(analysis["regularity"]["bedtime"]["average"],
                         "23:30")
        self.assertEqual(analysis["regularity"]["regularity_score"], 100.0)
        buckets = {b["bucket"]: b for b in analysis["buckets"]}
        self.assertEqual(buckets["7-8h"]["nights"], 14)

    def test_sleep_empty(self):
        analysis = WellbeingAPI().sleep_analysis()
        self.assertEqual(analysis["summary"]["nights"], 0)
        self.assertIsNone(analysis["regularity"]["regularity_score"])


class GoalTests(unittest.TestCase):
    def test_goal_progress_achieved(self):
        api = api_with_entries(days=14, mood=8.0)
        api.create_goal({"title": "Mood 7+", "metric": "mood", "target": 7,
                         "start_date": "2026-12-01",
                         "deadline": "2026-12-31"})
        progress = api.goal_progress(today=date(2026, 12, 14))[0]
        self.assertEqual(progress["current_value"], 8.0)
        self.assertTrue(progress["achieved"])
        self.assertEqual(progress["status"], "achieved")

    def test_goal_behind_and_missed(self):
        api = api_with_entries(days=5, mood=4.0)
        api.create_goal({"title": "Mood 9", "metric": "mood", "target": 9,
                         "start_date": "2026-12-01",
                         "deadline": "2026-12-10"})
        behind = api.goal_progress(today=date(2026, 12, 9))[0]
        self.assertIn(behind["status"], {"behind", "at risk"})
        missed = api.goal_progress(today=date(2026, 12, 20))[0]
        self.assertEqual(missed["status"], "missed")

    def test_entries_goal_pace(self):
        api = api_with_entries(days=5)
        api.create_goal({"title": "20 entries", "metric": "entries",
                         "target": 20, "start_date": "2026-12-01",
                         "deadline": "2026-12-31"})
        progress = api.goal_progress(today=date(2026, 12, 11))[0]
        self.assertEqual(progress["current_value"], 5.0)
        self.assertIsNotNone(progress["required_per_day"])

    def test_delete_goal(self):
        api = api_with_entries(days=1)
        goal = api.create_goal({"title": "G", "metric": "mood", "target": 7,
                                "deadline": "2027-01-31"})
        api.delete_goal(goal["id"])
        self.assertEqual(api.list_goals(), [])


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.api = api_with_entries(days=14)

    def test_search_filters(self):
        result = self.api.list_entries({"min_mood": 8})
        self.assertEqual(result["total"], 0)
        result = self.api.list_entries({"tags": [], "activities": ["walk"],
                                        "limit": 5})
        self.assertEqual(result["total"], 14)
        self.assertEqual(len(result["results"]), 5)

    def test_search_text_and_dates(self):
        result = self.api.list_entries(
            {"text": "calm", "start_date": "2026-12-05",
             "end_date": "2026-12-07"})
        self.assertEqual(result["total"], 3)

    def test_search_sort_descending(self):
        result = self.api.list_entries({"sort_by": "date",
                                        "descending": True, "limit": 1})
        self.assertEqual(result["results"][0]["date"], "2026-12-14")

    def test_search_unknown_filter(self):
        with self.assertRaises(Exception):
            self.api.list_entries({"bogus": 1})


class ReminderTests(unittest.TestCase):
    def test_next_daily_reminder(self):
        rule = ReminderRule(kind="daily", time="20:00")
        nxt = next_reminder(rule, datetime(2026, 12, 20, 21, 0))
        self.assertEqual(nxt, datetime(2026, 12, 21, 20, 0))

    def test_next_weekday_reminder_skips_weekend(self):
        rule = ReminderRule(kind="weekdays", time="09:00")
        # 2026-12-25 is a Friday; after 09:00 the next is Monday 28th.
        nxt = next_reminder(rule, datetime(2026, 12, 25, 10, 0))
        self.assertEqual(nxt.date(), date(2026, 12, 28))

    def test_interval_reminder(self):
        rule = ReminderRule(kind="interval", time="08:00", interval_days=3)
        nxt = next_reminder(rule, datetime(2026, 12, 20, 9, 0),
                            anchor=date(2026, 12, 20))
        self.assertEqual(nxt.date(), date(2026, 12, 23))

    def test_nudge_and_missed_days(self):
        today = date(2026, 12, 20)
        self.assertTrue(should_nudge({date(2026, 12, 15)}, today)["nudge"])
        self.assertFalse(should_nudge({today}, today)["nudge"])
        missed = missed_journal_days({date(2026, 12, 19)}, today,
                                     lookback_days=3)
        self.assertEqual(missed, ["2026-12-18", "2026-12-17"])

    def test_api_reminders(self):
        api = WellbeingAPI()
        api.create_reminder({"kind": "daily", "time": "20:30",
                             "label": "Evening journal"})
        upcoming = api.upcoming_reminders(
            count=3, now=datetime(2026, 12, 20, 12, 0))
        self.assertEqual(len(upcoming), 3)
        self.assertEqual(upcoming[0]["at"], "2026-12-20T20:30")


if __name__ == "__main__":
    unittest.main()
