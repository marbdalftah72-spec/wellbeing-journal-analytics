"""Wellbeing Journal Analytics — local-first journaling analytics.

Public surface: :class:`WellbeingAPI`, the domain models, configuration and
the typed exception hierarchy.  Subsystems (analytics, habits, sleep,
goals, sentiment, search, reports, import/export, reminders) are importable
as submodules for fine-grained use.
"""
from .api import WellbeingAPI
from .config import JournalConfig
from .exceptions import (ConfigurationError, CorruptDataError,
                         DuplicateError, ImportDataError, NotFoundError,
                         StorageError, ValidationError, WellbeingError)
from .models import Goal, Habit, HabitCheckIn, JournalEntry, ReminderRule
from .storage import JsonFileStore, MemoryStore

__version__ = "1.0.0"

__all__ = [
    "WellbeingAPI", "JournalConfig", "JournalEntry", "Goal", "Habit",
    "HabitCheckIn", "ReminderRule", "JsonFileStore", "MemoryStore",
    "WellbeingError", "ValidationError", "NotFoundError", "DuplicateError",
    "StorageError", "CorruptDataError", "ConfigurationError",
    "ImportDataError", "__version__",
]
