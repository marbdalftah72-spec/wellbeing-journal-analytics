"""Command-line interface.

Examples::

    python -m wellbeing_journal_analytics --db journal.json init
    python -m wellbeing_journal_analytics --db journal.json add \
        --date 2026-12-20 --mood 8 --sleep-hours 7.5 --tags calm,family
    python -m wellbeing_journal_analytics --db journal.json report \
        --period monthly --format markdown
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from . import __version__
from .api import WellbeingAPI
from .exceptions import WellbeingError


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def _split(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wellbeing-journal",
        description="Wellbeing Journal Analytics — local-first journaling "
                    "with trends, correlations, habits, goals and reports.")
    parser.add_argument("--db", default="journal.json",
                        help="path to the journal JSON file "
                             "(default: journal.json)")
    parser.add_argument("--version", action="version",
                        version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create an empty journal file if needed")
    sub.add_parser("health", help="show journal counts")

    add = sub.add_parser("add", help="add (or replace) a daily entry")
    add.add_argument("--date", default=date.today().isoformat())
    add.add_argument("--mood", type=float, required=True)
    add.add_argument("--energy", type=float)
    add.add_argument("--stress", type=float)
    add.add_argument("--focus", type=float)
    add.add_argument("--social", type=float)
    add.add_argument("--sleep-hours", type=float)
    add.add_argument("--sleep-quality", type=float)
    add.add_argument("--bedtime")
    add.add_argument("--wake-time")
    add.add_argument("--activities", help="comma-separated")
    add.add_argument("--tags", help="comma-separated")
    add.add_argument("--gratitude", help="comma-separated")
    add.add_argument("--notes", default="")
    add.add_argument("--weather", default="")
    add.add_argument("--location", default="")
    add.add_argument("--replace", action="store_true")

    listing = sub.add_parser("list", help="list/search entries")
    listing.add_argument("--start")
    listing.add_argument("--end")
    listing.add_argument("--min-mood", type=float)
    listing.add_argument("--tag")
    listing.add_argument("--text", default="")
    listing.add_argument("--sort", default="date")
    listing.add_argument("--descending", action="store_true")
    listing.add_argument("--limit", type=int, default=30)

    show = sub.add_parser("show", help="show one entry by date")
    show.add_argument("date")

    delete = sub.add_parser("delete", help="delete one entry by date")
    delete.add_argument("date")

    sub.add_parser("stats", help="headline summary statistics")
    sub.add_parser("insights", help="human-readable observations")
    sub.add_parser("sleep", help="sleep analysis")
    sub.add_parser("sentiment-trend", help="sentiment of notes over time")

    trends = sub.add_parser("trends", help="rolling trend for a field")
    trends.add_argument("--field", default="mood")
    trends.add_argument("--window", type=int, default=7)

    corr = sub.add_parser("correlate", help="correlate two fields")
    corr.add_argument("--x", default="sleep_hours")
    corr.add_argument("--y", default="mood")
    corr.add_argument("--lag", type=int, default=0)

    impact = sub.add_parser("impact", help="tag/activity impact on a field")
    impact.add_argument("--kind", default="activities",
                        choices=["activities", "tags"])
    impact.add_argument("--field", default="mood")

    report = sub.add_parser("report", help="generate a period report")
    report.add_argument("--period", default="monthly",
                        choices=["weekly", "monthly", "yearly", "all"])
    report.add_argument("--format", default="markdown",
                        choices=["markdown", "text", "csv", "html"])
    report.add_argument("--reference", help="date inside the period")
    report.add_argument("--out", help="write to this file instead of stdout")

    export = sub.add_parser("export", help="export entries")
    export.add_argument("--format", default="json",
                        choices=["json", "csv", "markdown"])
    export.add_argument("--out")

    imp = sub.add_parser("import", help="import entries from a file")
    imp.add_argument("file")
    imp.add_argument("--format", choices=["json", "csv"],
                     help="default: from file extension")
    imp.add_argument("--replace", action="store_true")

    habit = sub.add_parser("habit-add", help="define a habit")
    habit.add_argument("name")
    habit.add_argument("--cadence", default="daily",
                       choices=["daily", "weekdays", "weekends", "weekly"])
    habit.add_argument("--target-per-week", type=int, default=7)

    check = sub.add_parser("habit-check", help="check in a habit")
    check.add_argument("name")
    check.add_argument("--date", default=date.today().isoformat())
    check.add_argument("--missed", action="store_true")

    sub.add_parser("habits", help="habit statistics")

    goal = sub.add_parser("goal-add", help="define a goal")
    goal.add_argument("title")
    goal.add_argument("--metric", default="mood")
    goal.add_argument("--target", type=float, required=True)
    goal.add_argument("--direction", default="at_least",
                      choices=["at_least", "at_most"])
    goal.add_argument("--deadline", required=True)
    goal.add_argument("--start")

    sub.add_parser("goals", help="goal progress")

    reminder = sub.add_parser("reminder-add", help="add a reminder rule")
    reminder.add_argument("--kind", default="daily",
                          choices=["daily", "weekdays", "interval"])
    reminder.add_argument("--time", default="20:00")
    reminder.add_argument("--interval-days", type=int, default=1)
    reminder.add_argument("--label", default="Journal reminder")

    sub.add_parser("reminders", help="upcoming reminder firings")
    sub.add_parser("nudge", help="should you journal today?")
    return parser


def _entry_payload(args: argparse.Namespace) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "date": args.date, "mood": args.mood, "energy": args.energy,
        "stress": args.stress, "focus": args.focus, "social": args.social,
        "sleep_hours": args.sleep_hours, "sleep_quality": args.sleep_quality,
        "bedtime": args.bedtime, "wake_time": args.wake_time,
        "activities": _split(args.activities), "tags": _split(args.tags),
        "gratitude": _split(args.gratitude), "notes": args.notes,
        "weather": args.weather, "location": args.location,
    }
    return {k: v for k, v in payload.items() if v is not None}


def run(args: argparse.Namespace, api: WellbeingAPI) -> int:
    command = args.command
    if command == "init":
        api.store.save()
        _print_json({"initialized": True, **api.health()})
    elif command == "health":
        _print_json(api.health())
    elif command == "add":
        _print_json(api.create_entry(_entry_payload(args),
                                     replace=args.replace))
    elif command == "list":
        query: dict[str, Any] = {"sort_by": args.sort,
                                 "descending": args.descending,
                                 "limit": args.limit, "text": args.text}
        if args.start:
            query["start_date"] = args.start
        if args.end:
            query["end_date"] = args.end
        if args.min_mood is not None:
            query["min_mood"] = args.min_mood
        if args.tag:
            query["tags"] = [args.tag]
        result = api.list_entries(query)
        for entry in result["results"]:
            print(f"{entry['date']}  mood {entry['mood']:g}/10  "
                  f"wellbeing {entry['wellbeing_index']:g}/100  "
                  f"{', '.join(entry['tags'])}")
        print(f"({result['total']} matching entries)")
    elif command == "show":
        _print_json(api.get_entry(args.date))
    elif command == "delete":
        _print_json(api.delete_entry(args.date))
    elif command == "stats":
        _print_json(api.summary())
    elif command == "insights":
        for note in api.insights():
            print(f"- {note}")
    elif command == "sleep":
        _print_json(api.sleep_analysis())
    elif command == "sentiment-trend":
        _print_json(api.sentiment_trend())
    elif command == "trends":
        result = api.trends(args.field, args.window)
        print(f"{args.field} trend: {result['direction']} "
              f"(slope {result['regression']['slope']})")
        for point in result["points"]:
            print(f"{point['date']}  value={point['value']}  "
                  f"rolling={point['rolling_average']}")
    elif command == "correlate":
        _print_json(api.correlation(args.x, args.y, args.lag))
    elif command == "impact":
        _print_json(api.label_impact(args.kind, args.field))
    elif command == "report":
        content = api.report(args.period, args.format,
                             reference=args.reference)["content"]
        if args.out:
            Path(args.out).write_text(content, encoding="utf-8")
            print(f"report written to {args.out}")
        else:
            print(content, end="")
    elif command == "export":
        content = api.export(args.format)["content"]
        if args.out:
            Path(args.out).write_text(content, encoding="utf-8")
            print(f"export written to {args.out}")
        else:
            print(content, end="")
    elif command == "import":
        fmt = args.format or Path(args.file).suffix.lstrip(".").lower()
        text = Path(args.file).read_text(encoding="utf-8")
        _print_json(api.import_data(text, fmt, replace=args.replace))
    elif command == "habit-add":
        _print_json(api.create_habit({
            "name": args.name, "cadence": args.cadence,
            "target_per_week": args.target_per_week}))
    elif command == "habit-check":
        _print_json(api.check_in({"habit": args.name, "date": args.date,
                                  "done": not args.missed}))
    elif command == "habits":
        _print_json(api.habit_stats())
    elif command == "goal-add":
        payload = {"title": args.title, "metric": args.metric,
                   "target": args.target, "direction": args.direction,
                   "deadline": args.deadline}
        if args.start:
            payload["start_date"] = args.start
        _print_json(api.create_goal(payload))
    elif command == "goals":
        _print_json(api.goal_progress())
    elif command == "reminder-add":
        _print_json(api.create_reminder({
            "kind": args.kind, "time": args.time,
            "interval_days": args.interval_days, "label": args.label}))
    elif command == "reminders":
        _print_json(api.upcoming_reminders())
    elif command == "nudge":
        _print_json(api.nudge())
    else:  # pragma: no cover - argparse restricts choices
        raise WellbeingError(f"unknown command {command!r}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        api = WellbeingAPI(args.db)
        return run(args, api)
    except WellbeingError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
