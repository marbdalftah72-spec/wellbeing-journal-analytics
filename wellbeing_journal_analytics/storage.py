"""Persistence: a versioned JSON document store plus an in-memory store.

The on-disk format is a single JSON object::

    {"schema_version": 1, "config": {...}, "entries": [...],
     "goals": [...], "habits": [...], "check_ins": [...], "reminders": [...]}

Writes are atomic (write to a temp file in the same directory, fsync,
``os.replace``) and a rotating set of ``.bakN`` backups is kept when
configured.  A file that exists but does not parse raises
:class:`CorruptDataError` instead of silently resetting the journal.
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .config import JournalConfig
from .exceptions import CorruptDataError, StorageError
from .models import Goal, Habit, HabitCheckIn, JournalEntry, ReminderRule

SCHEMA_VERSION = 1
COLLECTIONS = ("entries", "goals", "habits", "check_ins", "reminders")


def empty_document(config: JournalConfig | None = None) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "config": (config or JournalConfig()).to_dict(),
        "entries": [],
        "goals": [],
        "habits": [],
        "check_ins": [],
        "reminders": [],
    }


class JournalStore:
    """Base store holding the whole journal document in memory."""

    def __init__(self, document: dict[str, Any] | None = None):
        self.document: dict[str, Any] = document or empty_document()

    # -- typed views -----------------------------------------------------
    @property
    def config(self) -> JournalConfig:
        return JournalConfig.from_dict(self.document.get("config"))

    def set_config(self, config: JournalConfig) -> None:
        self.document["config"] = config.to_dict()

    def entries(self) -> list[JournalEntry]:
        items = [JournalEntry.from_dict(d) for d in self.document["entries"]]
        return sorted(items, key=lambda e: e.date)

    def goals(self) -> list[Goal]:
        return [Goal.from_dict(d) for d in self.document["goals"]]

    def habits(self) -> list[Habit]:
        return [Habit.from_dict(d) for d in self.document["habits"]]

    def check_ins(self) -> list[HabitCheckIn]:
        items = [HabitCheckIn.from_dict(d) for d in self.document["check_ins"]]
        return sorted(items, key=lambda c: c.date)

    def reminders(self) -> list[ReminderRule]:
        return [ReminderRule.from_dict(d) for d in self.document["reminders"]]

    # -- mutation helpers --------------------------------------------------
    def replace_collection(self, name: str, records: list[Any]) -> None:
        if name not in COLLECTIONS:
            raise StorageError(f"unknown collection {name!r}")
        self.document[name] = [r.to_dict() if hasattr(r, "to_dict") else dict(r)
                               for r in records]
        # wellbeing_index is derived; never persist it.
        if name == "entries":
            for row in self.document[name]:
                row.pop("wellbeing_index", None)

    def save(self) -> None:  # pragma: no cover - overridden
        raise NotImplementedError

    def snapshot(self) -> dict[str, Any]:
        return copy.deepcopy(self.document)


class MemoryStore(JournalStore):
    """In-memory store; ``save`` is a no-op. Ideal for tests/embedding."""

    def save(self) -> None:
        return None


class JsonFileStore(JournalStore):
    """JSON file store with atomic writes and rotating backups."""

    def __init__(self, path: str | Path, keep_backups: int | None = None):
        self.path = Path(path)
        document = self._load()
        super().__init__(document)
        self.keep_backups = (
            keep_backups if keep_backups is not None else self.config.keep_backups
        )

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return empty_document()
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"cannot read {self.path}: {exc}") from exc
        if not raw.strip():
            return empty_document()
        try:
            document = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CorruptDataError(
                f"{self.path} is not valid JSON ({exc}); refusing to overwrite it"
            ) from exc
        if not isinstance(document, dict):
            raise CorruptDataError(f"{self.path} must contain a JSON object")
        version = document.get("schema_version", SCHEMA_VERSION)
        if version != SCHEMA_VERSION:
            raise CorruptDataError(
                f"unsupported schema_version {version!r}; expected {SCHEMA_VERSION}"
            )
        merged = empty_document()
        merged.update(document)
        for name in COLLECTIONS:
            if not isinstance(merged[name], list):
                raise CorruptDataError(f"collection {name!r} must be a list")
        return merged

    def _rotate_backups(self) -> None:
        if self.keep_backups <= 0 or not self.path.exists():
            return
        for index in range(self.keep_backups - 1, 0, -1):
            older = self.path.with_suffix(self.path.suffix + f".bak{index}")
            newer = self.path.with_suffix(self.path.suffix + f".bak{index + 1}")
            if older.exists():
                os.replace(older, newer)
        first = self.path.with_suffix(self.path.suffix + ".bak1")
        try:
            first.write_bytes(self.path.read_bytes())
        except OSError:
            pass  # backups are best-effort; the atomic write still proceeds

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.document, indent=2, ensure_ascii=False,
                             sort_keys=False) + "\n"
        self._rotate_backups()
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent), prefix=self.path.name + ".", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self.path)
        except OSError as exc:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise StorageError(f"cannot write {self.path}: {exc}") from exc
