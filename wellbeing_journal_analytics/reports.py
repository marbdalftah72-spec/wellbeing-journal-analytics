"""Report builders and renderers (Markdown / text / CSV / HTML).

A report is first built as a structured dict for a period (weekly, monthly,
yearly, or all time), then rendered.  Keeping build and render separate
means the API can return the structure and the CLI can print any format.
"""
from __future__ import annotations

import csv
import html
import io
from datetime import date, timedelta
from typing import Any

from . import analytics
from .exceptions import ValidationError
from .goals import all_goal_progress
from .habits import all_habit_stats
from .models import Goal, Habit, HabitCheckIn, JournalEntry
from .sentiment import analyze_sentiment, keywords
from .sleep import sleep_summary
from .utils import parse_date

PERIODS = ("weekly", "monthly", "yearly", "all")
FORMATS = ("markdown", "text", "csv", "html")


def period_bounds(period: str, reference: date) -> tuple[date | None, date]:
    """Inclusive [start, end] bounds for ``period`` containing reference."""
    if period == "weekly":
        start = reference - timedelta(days=reference.weekday())
        return start, start + timedelta(days=6)
    if period == "monthly":
        start = reference.replace(day=1)
        next_month = date(reference.year + (reference.month == 12),
                          (reference.month % 12) + 1, 1)
        return start, next_month - timedelta(days=1)
    if period == "yearly":
        return date(reference.year, 1, 1), date(reference.year, 12, 31)
    if period == "all":
        return None, reference
    raise ValidationError({"period": [f"must be one of {', '.join(PERIODS)}"]})


def build_report(entries: list[JournalEntry], period: str = "monthly",
                 reference: date | None = None,
                 habits: list[Habit] | None = None,
                 check_ins: list[HabitCheckIn] | None = None,
                 goals: list[Goal] | None = None,
                 sleep_target_hours: float = 8.0) -> dict[str, Any]:
    reference = reference or (entries[-1].day if entries else date.today())
    start, end = period_bounds(period, reference)
    scoped = [e for e in entries
              if (start is None or e.day >= start) and e.day <= end]
    previous: list[JournalEntry] = []
    if start is not None:
        length = (end - start).days + 1
        prev_start, prev_end = start - timedelta(days=length), start - timedelta(days=1)
        previous = [e for e in entries if prev_start <= e.day <= prev_end]

    def avg(rows: list[JournalEntry], field: str) -> float | None:
        values = [v for v in analytics.field_values(rows, field)
                  if v is not None]
        return round(sum(values) / len(values), 2) if values else None

    fields = ("mood", "energy", "stress", "sleep_hours", "sleep_quality",
              "wellbeing_index")
    averages = {f: avg(scoped, f) for f in fields}
    deltas = {}
    for f in fields:
        before = avg(previous, f)
        deltas[f] = (round(averages[f] - before, 2)
                     if averages[f] is not None and before is not None else None)

    sentiments = [analyze_sentiment(e.notes) for e in scoped if e.notes]
    sentiment_avg = (round(sum(s["normalized"] for s in sentiments)
                           / len(sentiments), 4) if sentiments else None)

    return {
        "period": period,
        "start": start.isoformat() if start else (
            scoped[0].date if scoped else None),
        "end": end.isoformat(),
        "entries": len(scoped),
        "previous_entries": len(previous),
        "averages": averages,
        "deltas_vs_previous": deltas,
        "consistency": analytics.consistency(scoped),
        "longest_streak": analytics.longest_streak(scoped),
        "sleep": sleep_summary(scoped, sleep_target_hours),
        "weekday_pattern": analytics.weekday_pattern(scoped, "mood"),
        "top_activities": analytics.top_labels(scoped, "activities", 5),
        "top_tags": analytics.top_labels(scoped, "tags", 5),
        "activity_impact": analytics.label_impact(
            scoped, "activities", "mood", min_count=2)[:5],
        "sentiment_average": sentiment_avg,
        "keywords": keywords([e.notes for e in scoped], limit=10),
        "habits": all_habit_stats(habits or [], check_ins or [],
                                  today=min(end, date.today())),
        "goals": all_goal_progress(goals or [], entries, habits, check_ins),
        "insights": analytics.insights(scoped),
        "best_day": analytics.summary(scoped)["best_day"] if scoped else None,
    }


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _delta_text(delta: float | None) -> str:
    if delta is None:
        return ""
    arrow = "▲" if delta > 0 else "▼" if delta < 0 else "■"
    return f" ({arrow} {abs(delta):g} vs previous)"


def render_markdown(report: dict[str, Any]) -> str:
    lines = [f"# Wellbeing report — {report['period']}",
             f"\n{report['start']} to {report['end']} · "
             f"{report['entries']} entries · consistency "
             f"{report['consistency']:.0%} · longest streak "
             f"{report['longest_streak']} days\n",
             "## Averages\n"]
    labels = {"mood": "Mood", "energy": "Energy", "stress": "Stress",
              "sleep_hours": "Sleep (hours)",
              "sleep_quality": "Sleep quality",
              "wellbeing_index": "Wellbeing index"}
    for field, label in labels.items():
        lines.append(f"- {label}: {_fmt(report['averages'][field])}"
                     f"{_delta_text(report['deltas_vs_previous'][field])}")
    sleep = report["sleep"]
    lines += ["\n## Sleep\n",
              f"- Nights recorded: {sleep['nights']}",
              f"- Average: {_fmt(sleep['average_hours'])}h "
              f"(target {sleep['target_hours']:g}h)",
              f"- Sleep debt: {sleep['sleep_debt_hours']:g}h total"]
    if report["top_activities"]:
        lines.append("\n## Top activities\n")
        lines += [f"- {r['label']} ({r['count']})"
                  for r in report["top_activities"]]
    if report["activity_impact"]:
        lines.append("\n## Activity impact on mood\n")
        for row in report["activity_impact"]:
            lines.append(f"- {row['label']}: {_fmt(row['delta'])} "
                         f"({row['count']} days)")
    if report["habits"]:
        lines.append("\n## Habits\n")
        for row in report["habits"]:
            lines.append(f"- {row['habit']}: {row['completion_rate']:.0%} "
                         f"completion, streak {row['current_streak']}, "
                         f"strength {row['strength']:.0%}")
    if report["goals"]:
        lines.append("\n## Goals\n")
        for row in report["goals"]:
            lines.append(f"- {row['title']}: {_fmt(row['current_value'])} / "
                         f"{row['target']:g} ({row['status']}, deadline "
                         f"{row['deadline']})")
    if report["keywords"]:
        lines.append("\n## Frequent words in reflections\n")
        lines.append(", ".join(f"{k['word']} ({k['count']})"
                               for k in report["keywords"]))
    lines.append("\n## Insights\n")
    lines += [f"- {note}" for note in report["insights"]]
    return "\n".join(lines) + "\n"


def render_text(report: dict[str, Any]) -> str:
    md = render_markdown(report)
    plain = []
    for line in md.splitlines():
        plain.append(line.lstrip("#").strip() if line.startswith("#")
                     else line.replace("**", ""))
    return "\n".join(plain) + "\n"


def render_csv(report: dict[str, Any]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "metric", "value", "delta_vs_previous"])
    writer.writerow(["period", report["period"],
                     f"{report['start']}..{report['end']}", ""])
    writer.writerow(["entries", "count", report["entries"], ""])
    for field, value in report["averages"].items():
        writer.writerow(["averages", field, _fmt(value),
                         _fmt(report["deltas_vs_previous"][field])])
    writer.writerow(["sleep", "average_hours",
                     _fmt(report["sleep"]["average_hours"]), ""])
    writer.writerow(["sleep", "sleep_debt_hours",
                     report["sleep"]["sleep_debt_hours"], ""])
    for row in report["weekday_pattern"]:
        writer.writerow(["weekday_mood", row["weekday"],
                         _fmt(row["average"]), ""])
    for row in report["habits"]:
        writer.writerow(["habit_completion", row["habit"],
                         row["completion_rate"], ""])
    for row in report["goals"]:
        writer.writerow(["goal", row["title"],
                         _fmt(row["current_value"]), row["status"]])
    return buffer.getvalue()


def render_html(report: dict[str, Any]) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(field)}</td><td>{_fmt(value)}</td>"
        f"<td>{_fmt(report['deltas_vs_previous'][field])}</td></tr>"
        for field, value in report["averages"].items())
    insights = "".join(f"<li>{html.escape(note)}</li>"
                       for note in report["insights"])
    title = f"Wellbeing report — {report['period']}"
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{html.escape(title)}</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:760px;"
        "margin:2rem auto;padding:0 1rem;line-height:1.5}"
        "table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #ccc;padding:.4rem .6rem;text-align:left}"
        "</style></head><body>"
        f"<h1>{html.escape(title)}</h1>"
        f"<p>{report['start']} to {report['end']} · {report['entries']} "
        f"entries · consistency {report['consistency']:.0%}</p>"
        "<h2>Averages</h2><table><tr><th>Metric</th><th>Average</th>"
        f"<th>Delta vs previous</th></tr>{rows}</table>"
        f"<h2>Insights</h2><ul>{insights}</ul>"
        "</body></html>\n"
    )


_RENDERERS = {"markdown": render_markdown, "text": render_text,
              "csv": render_csv, "html": render_html}


def render_report(report: dict[str, Any], format: str) -> str:
    renderer = _RENDERERS.get(format.lower())
    if renderer is None:
        raise ValidationError(
            {"format": [f"must be one of {', '.join(FORMATS)}"]})
    return renderer(report)


def parse_reference(value: str | None) -> date | None:
    return parse_date(value) if value else None
