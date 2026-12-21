"""Typed exception hierarchy for Wellbeing Journal Analytics.

Every error raised by the public API/CLI derives from
:class:`WellbeingError`, so callers can catch one base class while still
being able to distinguish validation, storage and lookup failures.
"""
from __future__ import annotations


class WellbeingError(Exception):
    """Base class for all errors raised by this package."""

    code = "wellbeing_error"


class ValidationError(WellbeingError):
    """Raised when user-supplied data fails validation.

    Carries a mapping of ``field -> [messages]`` so interfaces can render
    per-field errors instead of one opaque string.
    """

    code = "validation_error"

    def __init__(self, errors: dict[str, list[str]] | str):
        if isinstance(errors, str):
            errors = {"_": [errors]}
        self.errors: dict[str, list[str]] = errors
        summary = "; ".join(
            f"{field}: {', '.join(messages)}"
            for field, messages in sorted(errors.items())
        )
        super().__init__(summary)


class NotFoundError(WellbeingError):
    """Raised when a requested record does not exist."""

    code = "not_found"


class DuplicateError(WellbeingError):
    """Raised when creating a record that conflicts with an existing one."""

    code = "duplicate"


class StorageError(WellbeingError):
    """Raised when the journal file cannot be read or written."""

    code = "storage_error"


class CorruptDataError(StorageError):
    """Raised when stored data exists but cannot be parsed/validated."""

    code = "corrupt_data"


class ConfigurationError(WellbeingError):
    """Raised for invalid configuration values."""

    code = "configuration_error"


class ImportDataError(WellbeingError):
    """Raised when an import payload is structurally unusable."""

    code = "import_error"
