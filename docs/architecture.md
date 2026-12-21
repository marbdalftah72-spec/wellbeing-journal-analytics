# Architecture

Wellbeing Journal Analytics is layered so each subsystem can be used and
tested in isolation:

```
CLI (cli.py) ──────────────┐
                           ▼
API facade (api.py) ──► validation.py ──► models.py
        │                                    ▲
        ├──► analytics.py ──► statistics.py  │
        ├──► habits.py / sleep.py / goals.py │
        ├──► sentiment.py / search.py        │
        ├──► reports.py / exporters.py / importers.py
        ├──► reminders.py
        └──► storage.py (JSON file / memory)
```

## Layers

- **Domain** (`models.py`, `config.py`, `exceptions.py`, `utils.py`) —
  dataclasses, tunables, typed errors, date/label helpers. No I/O.
- **Validation** (`validation.py`) — the single boundary where untrusted
  dicts become cleaned records. Collects all field errors at once.
- **Persistence** (`storage.py`) — one versioned JSON document. Atomic
  writes (temp file + fsync + `os.replace`), rotating `.bakN` backups,
  corruption refusal (a broken file is never silently reset).
- **Analytics** (`statistics.py`, `analytics.py`, `sentiment.py`) — pure
  functions over entry lists: descriptive stats, rolling averages,
  regression, Pearson/Spearman correlation (with calendar lag), streaks,
  weekday/period patterns, label impact, lexicon sentiment.
- **Subsystems** (`habits.py`, `sleep.py`, `goals.py`, `reminders.py`,
  `search.py`) — each owns one concern and depends only on models +
  statistics.
- **Presentation** (`reports.py`, `exporters.py`, `importers.py`) — build
  structured report dicts, then render Markdown/text/CSV/HTML.
- **Interfaces** (`api.py`, `cli.py`) — a REST-shaped in-process facade and
  an argparse CLI. Both share validation and error types.

## Key decisions

1. **One entry per calendar day** — enforced by the API (duplicate dates
   raise unless `replace=True`). This makes streaks, lags and consistency
   unambiguous.
2. **Derived values are never persisted** — `wellbeing_index` is computed
   on read, so improving the formula never requires a data migration.
3. **Graceful emptiness** — statistics over an empty journal return `None`
   / empty structures instead of raising; a new journal is a valid state.
4. **Association, not causation** — label-impact and correlation outputs
   are labelled as associations in reports and docs.
5. **Stdlib only** — `json`, `csv`, `argparse`, `dataclasses`, `datetime`,
   `math`, `re`, `collections`. Runs anywhere Python 3.10+ runs.
