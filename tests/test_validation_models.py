import unittest
from datetime import date

from wellbeing_journal_analytics import JournalConfig, WellbeingAPI
from wellbeing_journal_analytics.config import JournalConfig as Cfg
from wellbeing_journal_analytics.exceptions import (ConfigurationError,
                                                    DuplicateError,
                                                    NotFoundError,
                                                    ValidationError)
from wellbeing_journal_analytics.models import Habit, JournalEntry
from wellbeing_journal_analytics.utils import (date_range, parse_date,
                                               slugify)
from wellbeing_journal_analytics.validation import (validate_entry,
                                                    validate_goal,
                                                    validate_habit)


class ValidationTests(unittest.TestCase):
    def test_valid_entry_cleaned(self):
        cleaned = validate_entry({"date": "2026-12-20", "mood": 8,
                                  "tags": [" Calm ", "calm", "Family"]})
        self.assertEqual(cleaned["mood"], 8.0)
        self.assertEqual(cleaned["tags"], ["calm", "family"])

    def test_missing_mood_and_date(self):
        with self.assertRaises(ValidationError) as ctx:
            validate_entry({})
        self.assertIn("mood", ctx.exception.errors)
        self.assertIn("date", ctx.exception.errors)

    def test_mood_out_of_range(self):
        with self.assertRaises(ValidationError):
            validate_entry({"date": "2026-12-20", "mood": 11})

    def test_mood_bool_rejected(self):
        with self.assertRaises(ValidationError):
            validate_entry({"date": "2026-12-20", "mood": True})

    def test_bad_date_rejected(self):
        with self.assertRaises(ValidationError):
            validate_entry({"date": "20-12-2026", "mood": 5})

    def test_sleep_hours_range(self):
        with self.assertRaises(ValidationError):
            validate_entry({"date": "2026-12-20", "mood": 5,
                            "sleep_hours": 30})

    def test_bad_bedtime_rejected(self):
        with self.assertRaises(ValidationError):
            validate_entry({"date": "2026-12-20", "mood": 5,
                            "bedtime": "25:00"})

    def test_comma_string_labels(self):
        cleaned = validate_entry({"date": "2026-12-20", "mood": 5,
                                  "activities": "walk, reading"})
        self.assertEqual(cleaned["activities"], ["walk", "reading"])

    def test_too_many_tags(self):
        cfg = Cfg(max_tags_per_entry=2)
        with self.assertRaises(ValidationError):
            validate_entry({"date": "2026-12-20", "mood": 5,
                            "tags": ["a", "b", "c"]}, cfg)

    def test_goal_validation(self):
        cleaned = validate_goal({"title": "Mood", "metric": "mood",
                                 "target": 7, "deadline": "2027-01-31"})
        self.assertEqual(cleaned["direction"], "at_least")
        with self.assertRaises(ValidationError):
            validate_goal({"title": "", "metric": "nope", "target": "x",
                           "deadline": "2027-01-31"})

    def test_goal_deadline_before_start(self):
        with self.assertRaises(ValidationError):
            validate_goal({"title": "M", "target": 7,
                           "start_date": "2027-02-01",
                           "deadline": "2027-01-01"})

    def test_habit_validation(self):
        cleaned = validate_habit({"name": "Walk", "cadence": "weekdays",
                                  "target_per_week": 5})
        self.assertEqual(cleaned["cadence"], "weekdays")
        with self.assertRaises(ValidationError):
            validate_habit({"name": "Walk", "target_per_week": 9})

    def test_config_validation(self):
        with self.assertRaises(ConfigurationError):
            JournalConfig(sleep_target_hours=30)
        cfg = JournalConfig.from_dict({"rolling_window_days": 14,
                                       "unknown_key": 1})
        self.assertEqual(cfg.rolling_window_days, 14)
        self.assertEqual(cfg.extra["unknown_key"], 1)


class ModelTests(unittest.TestCase):
    def test_wellbeing_index_bounds(self):
        low = JournalEntry(date="2026-12-20", mood=1, stress=10)
        high = JournalEntry(date="2026-12-20", mood=10, energy=10,
                            stress=1, sleep_quality=10)
        self.assertLess(low.wellbeing_index(), 20)
        self.assertGreater(high.wellbeing_index(), 90)

    def test_entry_round_trip(self):
        entry = JournalEntry(date="2026-12-20", mood=7, tags=["calm"])
        clone = JournalEntry.from_dict(entry.to_dict())
        self.assertEqual(clone.tags, ["calm"])
        self.assertEqual(clone.mood, 7)

    def test_habit_due_cadences(self):
        monday = date(2026, 12, 21)
        saturday = date(2026, 12, 26)
        self.assertTrue(Habit(name="x", cadence="weekdays").is_due_on(monday))
        self.assertFalse(Habit(name="x", cadence="weekdays").is_due_on(saturday))
        self.assertTrue(Habit(name="x", cadence="weekends").is_due_on(saturday))
        self.assertTrue(Habit(name="x", cadence="daily").is_due_on(saturday))

    def test_utils(self):
        self.assertEqual(parse_date("2026-12-20"), date(2026, 12, 20))
        self.assertEqual(slugify("Morning Walk!"), "morning-walk")
        self.assertEqual(len(list(date_range(date(2026, 12, 1),
                                             date(2026, 12, 3)))), 3)


class ApiEntryTests(unittest.TestCase):
    def setUp(self):
        self.api = WellbeingAPI()
        self.api.create_entry({"date": "2026-12-20", "mood": 8,
                               "tags": ["calm"], "notes": "Good day"})

    def test_duplicate_date_rejected(self):
        with self.assertRaises(DuplicateError):
            self.api.create_entry({"date": "2026-12-20", "mood": 5})

    def test_replace_entry(self):
        updated = self.api.create_entry({"date": "2026-12-20", "mood": 6},
                                        replace=True)
        self.assertEqual(updated["mood"], 6.0)

    def test_get_update_delete(self):
        self.assertEqual(self.api.get_entry("2026-12-20")["mood"], 8.0)
        self.api.update_entry("2026-12-20", {"energy": 9})
        self.assertEqual(self.api.get_entry("2026-12-20")["energy"], 9.0)
        self.api.delete_entry("2026-12-20")
        with self.assertRaises(NotFoundError):
            self.api.get_entry("2026-12-20")

    def test_health(self):
        health = self.api.health()
        self.assertEqual(health["entries"], 1)
        self.assertEqual(health["status"], "ok")


if __name__ == "__main__":
    unittest.main()
