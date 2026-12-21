"""Import entries from JSON or CSV text with per-row error reporting.

Importing never fails wholesale because of one bad row: valid rows are
returned as cleaned dicts and invalid rows are reported with their index
and field errors, so the caller can fix and retry just those.
"""
from __future__ import annotations

import csv
import io
import json
from typing import Any

from .config import JournalConfig
from .exceptions import ImportDataError, ValidationError
from .validation import validate_entry

_NUMERIC = ("mood", "energy", "stress", "focus", "social",
            "sleep_hours", "sleep_quality")
_LISTS = ("activities", "tags", "gratitude")


def _collect(rows: list[Any], cfg: JournalConfig) -> dict[str, Any]:
    cleaned: list[dict] = []
    errors: list[dict] = []
    for index, row in enumerate(rows):
        try:
            cleaned.append(validate_entry(row, cfg))
        except ValidationError as exc:
            errors.append({"index": index, "errors": exc.errors})
    return {"imported": cleaned, "errors": errors,
            "imported_count": len(cleaned), "error_count": len(errors)}


def import_json(text: str, cfg: JournalConfig | None = None) -> dict[str, Any]:
    cfg = cfg or JournalConfig()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ImportDataError(f"invalid JSON: {exc}") from exc
    if isinstance(payload, dict):
        rows = payload.get("entries")
        if rows is None:
            raise ImportDataError(
                "JSON object must contain an 'entries' list")
    elif isinstance(payload, list):
        rows = payload
    else:
        raise ImportDataError("JSON must be a list or an object with 'entries'")
    if not isinstance(rows, list):
        raise ImportDataError("'entries' must be a list")
    return _collect(rows, cfg)


def import_csv(text: str, cfg: JournalConfig | None = None) -> dict[str, Any]:
    cfg = cfg or JournalConfig()
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ImportDataError("CSV must have a header row")
    headers = {h.strip().lower() for h in reader.fieldnames if h}
    if "date" not in headers or "mood" not in headers:
        raise ImportDataError("CSV header must include at least date and mood")
    rows: list[dict[str, Any]] = []
    for raw in reader:
        row: dict[str, Any] = {}
        for key, value in raw.items():
            if key is None or value is None:
                continue
            name = key.strip().lower()
            value = value.strip()
            if value == "":
                continue
            if name in _NUMERIC:
                try:
                    row[name] = float(value)
                except ValueError:
                    row[name] = value  # validation will report it
            elif name in _LISTS:
                row[name] = [part.strip() for part in value.split(";")
                             if part.strip()]
            elif name in {"date", "bedtime", "wake_time", "notes",
                          "weather", "location"}:
                row[name] = value
        rows.append(row)
    return _collect(rows, cfg)


def import_entries(text: str, format: str,
                   cfg: JournalConfig | None = None) -> dict[str, Any]:
    fmt = format.lower()
    if fmt == "json":
        return import_json(text, cfg)
    if fmt == "csv":
        return import_csv(text, cfg)
    raise ImportDataError(f"unsupported import format {format!r}; use json or csv")
