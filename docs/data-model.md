# Data model

The journal is one JSON document (schema version 1):

```json
{
  "schema_version": 1,
  "config": { "sleep_target_hours": 8.0, "rolling_window_days": 7, "...": "..." },
  "entries":   [ { "id": "entry_…", "date": "2026-12-20", "mood": 8.0, "...": "..." } ],
  "goals":     [ { "id": "goal_…", "title": "…", "metric": "mood", "target": 7.0,
                   "direction": "at_least", "start_date": "2026-12-01",
                   "deadline": "2027-01-31", "description": "", "archived": false } ],
  "habits":    [ { "id": "habit_…", "name": "Morning walk", "cadence": "daily",
                   "target_per_week": 5, "description": "", "archived": false } ],
  "check_ins": [ { "id": "checkin_…", "habit": "Morning walk",
                   "date": "2026-12-20", "done": true, "note": "" } ],
  "reminders": [ { "id": "reminder_…", "kind": "daily", "time": "20:00",
                   "interval_days": 1, "label": "Journal reminder" } ]
}
```

## Entry fields

| Field | Type | Rules |
|---|---|---|
| `date` | string | `YYYY-MM-DD`, unique per journal |
| `mood` | number | required, 1–10 |
| `energy`, `stress`, `focus`, `social`, `sleep_quality` | number \| null | 1–10 |
| `sleep_hours` | number \| null | 0–24 |
| `bedtime`, `wake_time` | string \| null | `HH:MM` |
| `activities`, `tags`, `gratitude` | string[] | normalized lowercase labels, de-duplicated |
| `notes`, `weather`, `location` | string | free text (notes up to 20,000 chars by default) |

`wellbeing_index` (0–100) is derived on read: weighted mean of mood (×3),
energy (×1.5), sleep quality (×1.5), inverted stress (×2), focus (×1) and
social (×1), renormalized over present fields, rescaled from 1–10 to 0–100.

## Invariants

- At most one entry per date; at most one check-in per habit per date.
- Habit names are unique case-insensitively; check-ins reference habits by
  name so the file stays human-readable and hand-editable.
- Writes are atomic; up to `keep_backups` rotating `.bakN` copies are kept.
- Unknown config keys are preserved under `config.extra`.
