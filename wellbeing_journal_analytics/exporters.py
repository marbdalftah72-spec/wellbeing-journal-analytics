"""Export journal entries to JSON, CSV and Markdown."""
from __future__ import annotations

import csv
import io
import json

from .exceptions import ValidationError
from .models import JournalEntry

CSV_COLUMNS = ["date", "mood", "energy", "stress", "focus", "social",
               "sleep_hours", "sleep_quality", "bedtime", "wake_time",
               "activities", "tags", "gratitude", "weather", "location",
               "notes", "wellbeing_index"]
EXPORT_FORMATS = ("json", "csv", "markdown")


def export_json(entries: list[JournalEntry]) -> str:
    payload = {"entries": [e.to_dict() for e in entries],
               "count": len(entries)}
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def export_csv(entries: list[JournalEntry]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for entry in entries:
        row = entry.to_dict()
        for list_field in ("activities", "tags", "gratitude"):
            row[list_field] = ";".join(row[list_field])
        writer.writerow({col: ("" if row.get(col) is None else row.get(col))
                         for col in CSV_COLUMNS})
    return buffer.getvalue()


def _score_text(label: str, value: float | None) -> str | None:
    return None if value is None else f"{label} {value:g}/10"


def export_markdown(entries: list[JournalEntry], title: str = "Wellbeing Journal") -> str:
    lines = [f"# {title}", "", f"{len(entries)} entr"
             f"{'y' if len(entries) == 1 else 'ies'} exported.", ""]
    for entry in entries:
        lines.append(f"## {entry.date} — wellbeing {entry.wellbeing_index():g}/100")
        scores = [s for s in (
            _score_text("Mood", entry.mood),
            _score_text("Energy", entry.energy),
            _score_text("Stress", entry.stress),
            _score_text("Focus", entry.focus),
            _score_text("Social", entry.social),
            _score_text("Sleep quality", entry.sleep_quality),
        ) if s]
        if entry.sleep_hours is not None:
            scores.append(f"Slept {entry.sleep_hours:g}h")
        if scores:
            lines.append("")
            lines.append(" · ".join(scores))
        if entry.activities:
            lines.append(f"\nActivities: {', '.join(entry.activities)}")
        if entry.tags:
            lines.append(f"\nTags: {', '.join('#' + t.replace(' ', '-') for t in entry.tags)}")
        if entry.gratitude:
            lines.append("\nGrateful for:")
            lines.extend(f"- {item}" for item in entry.gratitude)
        if entry.notes:
            lines.append(f"\n{entry.notes}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def export_entries(entries: list[JournalEntry], format: str) -> str:
    fmt = format.lower()
    if fmt == "json":
        return export_json(entries)
    if fmt == "csv":
        return export_csv(entries)
    if fmt in {"markdown", "md"}:
        return export_markdown(entries)
    raise ValidationError(
        {"format": [f"must be one of {', '.join(EXPORT_FORMATS)}"]})
