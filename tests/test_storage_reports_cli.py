import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path

from wellbeing_journal_analytics import WellbeingAPI
from wellbeing_journal_analytics.cli import main as cli_main
from wellbeing_journal_analytics.exceptions import CorruptDataError


def filled_api():
    api = WellbeingAPI()
    start = date(2026, 11, 15)
    for i in range(45):
        day = start + timedelta(days=i)
        api.create_entry({
            "date": day.isoformat(), "mood": 6 + (i % 4),
            "energy": 6, "stress": 4, "sleep_hours": 7.5,
            "sleep_quality": 8, "activities": ["walk", "reading"],
            "tags": ["calm"], "gratitude": ["sunshine"],
            "notes": "Calm and grateful day.",
        })
    return api


class StorageTests(unittest.TestCase):
    def test_file_round_trip_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "journal.json"
            api = WellbeingAPI(path)
            api.create_entry({"date": "2026-12-20", "mood": 8})
            api.create_entry({"date": "2026-12-21", "mood": 7})
            reloaded = WellbeingAPI(path)
            self.assertEqual(reloaded.health()["entries"], 2)
            self.assertTrue((Path(tmp) / "journal.json.bak1").exists())
            document = json.loads(path.read_text())
            self.assertEqual(document["schema_version"], 1)
            self.assertNotIn("wellbeing_index", document["entries"][0])

    def test_corrupt_file_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "journal.json"
            path.write_text("{not json")
            with self.assertRaises(CorruptDataError):
                WellbeingAPI(path)

    def test_wrong_schema_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "journal.json"
            path.write_text(json.dumps({"schema_version": 99}))
            with self.assertRaises(CorruptDataError):
                WellbeingAPI(path)


class ReportExportImportTests(unittest.TestCase):
    def setUp(self):
        self.api = filled_api()

    def test_monthly_report_markdown(self):
        report = self.api.report("monthly", "markdown",
                                 reference="2026-12-10")
        self.assertIn("# Wellbeing report", report["content"])
        self.assertGreater(report["data"]["entries"], 0)
        self.assertIsNotNone(report["data"]["deltas_vs_previous"]["mood"])

    def test_report_formats(self):
        for fmt, marker in [("text", "Wellbeing report"),
                            ("csv", "section,metric"),
                            ("html", "<!DOCTYPE html>")]:
            content = self.api.report("all", fmt)["content"]
            self.assertIn(marker, content)

    def test_weekly_and_yearly_bounds(self):
        weekly = self.api.report("weekly", "markdown",
                                 reference="2026-12-16")["data"]
        self.assertEqual(weekly["start"], "2026-12-14")
        yearly = self.api.report("yearly", "markdown",
                                 reference="2026-12-16")["data"]
        self.assertEqual(yearly["start"], "2026-01-01")
        self.assertEqual(yearly["entries"], 45)

    def test_export_formats(self):
        exported = json.loads(self.api.export("json")["content"])
        self.assertEqual(exported["count"], 45)
        csv_text = self.api.export("csv")["content"]
        self.assertTrue(csv_text.startswith("date,mood"))
        self.assertIn("walk;reading", csv_text)
        markdown = self.api.export("markdown")["content"]
        self.assertIn("## 2026-11-15", markdown)

    def test_import_json_with_row_errors(self):
        api = WellbeingAPI()
        payload = json.dumps({"entries": [
            {"date": "2026-12-01", "mood": 7},
            {"date": "bad", "mood": 7},
            {"date": "2026-12-02", "mood": 99},
        ]})
        result = api.import_data(payload, "json")
        self.assertEqual(result["created"], 1)
        self.assertEqual(result["error_count"], 2)

    def test_import_csv_and_duplicate_skip(self):
        csv_text = ("date,mood,sleep_hours,tags,notes\n"
                    "2026-12-01,7,7.5,calm;family,Good day\n"
                    "2026-12-02,6,6.5,busy,Busy day\n")
        api = WellbeingAPI()
        result = api.import_data(csv_text, "csv")
        self.assertEqual(result["created"], 2)
        again = api.import_data(csv_text, "csv")
        self.assertEqual(again["skipped_duplicates"], 2)
        entry = api.get_entry("2026-12-01")
        self.assertEqual(entry["tags"], ["calm", "family"])

    def test_export_import_round_trip(self):
        exported = self.api.export("csv")["content"]
        fresh = WellbeingAPI()
        result = fresh.import_data(exported, "csv")
        self.assertEqual(result["created"], 45)
        self.assertEqual(fresh.summary()["entries"], 45)


class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli_main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "journal.json")
            code, out, _ = self.run_cli("--db", db, "init")
            self.assertEqual(code, 0)
            code, out, _ = self.run_cli(
                "--db", db, "add", "--date", "2026-12-20", "--mood", "8",
                "--sleep-hours", "7.5", "--tags", "calm,family",
                "--notes", "Calm day")
            self.assertEqual(code, 0)
            self.assertIn('"mood": 8.0', out)
            code, out, _ = self.run_cli("--db", db, "list")
            self.assertIn("2026-12-20", out)
            code, out, _ = self.run_cli("--db", db, "stats")
            self.assertIn('"entries": 1', out)
            code, out, _ = self.run_cli("--db", db, "report",
                                        "--period", "monthly",
                                        "--reference", "2026-12-20")
            self.assertIn("Wellbeing report", out)
            code, out, _ = self.run_cli("--db", db, "habit-add", "Walk")
            self.assertEqual(code, 0)
            code, out, _ = self.run_cli("--db", db, "habit-check", "Walk",
                                        "--date", "2026-12-20")
            self.assertEqual(code, 0)
            code, out, _ = self.run_cli("--db", db, "goal-add", "Mood 7",
                                        "--target", "7",
                                        "--deadline", "2027-01-31")
            self.assertEqual(code, 0)
            code, out, _ = self.run_cli("--db", db, "export",
                                        "--format", "csv")
            self.assertIn("date,mood", out)

    def test_cli_validation_error_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "journal.json")
            code, _, err = self.run_cli("--db", db, "add", "--mood", "99")
            self.assertEqual(code, 1)
            self.assertIn("error:", err)

    def test_cli_missing_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "journal.json")
            code, _, err = self.run_cli("--db", db, "show", "2026-01-01")
            self.assertEqual(code, 1)
            self.assertIn("no entry", err)


if __name__ == "__main__":
    unittest.main()
