# API reference

`WellbeingAPI(source=None, config=None)` — `source` is a JSON file path, a
store object, or `None` for in-memory. All methods return plain dicts/lists
and raise subclasses of `WellbeingError` (`ValidationError` with a
field-error map, `NotFoundError`, `DuplicateError`, `StorageError`).

## Entries

| Method | Description |
|---|---|
| `create_entry(data, replace=False)` | Validate + store one entry; duplicate date raises unless `replace` |
| `get_entry(date)` | One entry by ISO date |
| `update_entry(date, changes)` | Merge changes into an existing entry |
| `delete_entry(date)` | Remove an entry |
| `list_entries(query=None)` | Search: dict filters or `EntryQuery`; returns `{total, offset, limit, results}` |

Entry fields: `date` (required), `mood` 1–10 (required), `energy`,
`stress`, `focus`, `social`, `sleep_quality` (1–10), `sleep_hours` 0–24,
`bedtime`/`wake_time` `HH:MM`, `activities`, `tags`, `gratitude` (label
lists), `notes`, `weather`, `location`. Responses add `id` and the derived
`wellbeing_index` (0–100).

Search filters: `start_date`, `end_date`, `min_mood`, `max_mood`,
`min_energy`, `max_stress`, `min_sleep_hours`, `tags` (all), `any_tags`,
`activities`, `text`, `sentiment_label`, `sort_by`, `descending`,
`limit`, `offset`.

## Analytics

- `summary()` — counts, span, per-field averages, streaks, consistency,
  best/hardest day.
- `field_statistics(field)` — count/mean/median/mode/min/max/stdev/p25/p75/IQR.
- `trends(field="mood", window=7)` — points with rolling average +
  exponential smoothing, regression, direction.
- `correlation(x, y, lag_days=0)` — Pearson + Spearman, strength label.
  `lag_days=1` pairs today’s `x` with tomorrow’s `y`.
- `correlation_matrix()`, `weekday_pattern(field)`,
  `period_averages(field, period)`, `label_impact(kind, field)`,
  `top_labels(kind, limit)`, `insights()`, `missing_days()`.

Numeric fields: `mood`, `energy`, `stress`, `focus`, `social`,
`sleep_hours`, `sleep_quality`, `wellbeing_index`.

## Sentiment & sleep

- `sentiment(text)` — lexicon score with negation/intensifiers, label.
- `sentiment_trend()`, `keywords(limit)`.
- `sleep_analysis()` — summary vs target, debt, bedtime/wake regularity
  (midnight-safe), duration buckets with next-day mood, correlations.

## Habits, goals, reminders

- `create_habit({name, cadence, target_per_week})`, `list_habits()`,
  `delete_habit(name)`, `check_in({habit, date, done})`,
  `habit_stats()`, `habit_calendar(name, year, month)`, `habit_overview()`.
  Cadences: `daily`, `weekdays`, `weekends`, `weekly`.
- `create_goal({title, metric, target, direction, deadline, start_date})`,
  `list_goals()`, `delete_goal(id)`, `goal_progress()` — status is one of
  achieved / on track / at risk / behind / missed / archived / no data.
- `create_reminder({kind, time, interval_days, label})`,
  `list_reminders()`, `upcoming_reminders(count)`, `nudge()`.

## Reports, import, export

- `report(period="monthly", format="markdown", reference=None)` —
  `{period, format, data, content}`; periods weekly/monthly/yearly/all,
  formats markdown/text/csv/html. Includes averages with deltas vs the
  previous period, sleep, habits, goals, keywords and insights.
- `export(format)` — json/csv/markdown content for all entries.
- `import_data(text, format, replace=False)` — json/csv; returns created /
  skipped-duplicate counts plus per-row errors.
- `health()` — record counts and status.
