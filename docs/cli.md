# CLI reference

```
python -m wellbeing_journal_analytics [--db PATH] <command> [options]
```

`--db` defaults to `journal.json` in the current directory. Exit code is
`0` on success, `1` on a validation/storage error (message on stderr).

| Command | Purpose |
|---|---|
| `init` | Create the journal file if needed |
| `health` | Record counts |
| `add --mood N [--date YYYY-MM-DD] [--energy --stress --focus --social N] [--sleep-hours H] [--sleep-quality N] [--bedtime HH:MM] [--wake-time HH:MM] [--activities a,b] [--tags a,b] [--gratitude a,b] [--notes TEXT] [--weather TEXT] [--location TEXT] [--replace]` | Add/replace an entry |
| `list [--start --end --min-mood --tag --text --sort --descending --limit]` | Search entries |
| `show DATE` / `delete DATE` | Inspect/remove one entry |
| `stats` | Headline summary (JSON) |
| `insights` | Human-readable observations |
| `trends [--field mood] [--window 7]` | Rolling trend |
| `correlate [--x sleep_hours] [--y mood] [--lag 0]` | Correlation |
| `impact [--kind activities\|tags] [--field mood]` | Label impact |
| `sleep` | Sleep analysis (JSON) |
| `sentiment-trend` | Note sentiment over time (JSON) |
| `report [--period weekly\|monthly\|yearly\|all] [--format markdown\|text\|csv\|html] [--reference DATE] [--out FILE]` | Period report |
| `export [--format json\|csv\|markdown] [--out FILE]` | Export entries |
| `import FILE [--format json\|csv] [--replace]` | Import entries |
| `habit-add NAME [--cadence daily\|weekdays\|weekends\|weekly] [--target-per-week N]` | Define a habit |
| `habit-check NAME [--date DATE] [--missed]` | Record a check-in |
| `habits` | Habit statistics (JSON) |
| `goal-add TITLE --target N --deadline DATE [--metric mood] [--direction at_least\|at_most] [--start DATE]` | Define a goal |
| `goals` | Goal progress (JSON) |
| `reminder-add [--kind daily\|weekdays\|interval] [--time HH:MM] [--interval-days N] [--label TEXT]` | Add a reminder rule |
| `reminders` | Next reminder firings |
| `nudge` | Whether journaling today is overdue |

## Example session

```bash
python -m wellbeing_journal_analytics --db journal.json init
python -m wellbeing_journal_analytics --db journal.json add \
  --date 2026-12-20 --mood 8 --energy 7 --stress 3 --sleep-hours 7.5 \
  --activities walk,reading --tags calm --notes "Calm and productive."
python -m wellbeing_journal_analytics --db journal.json habit-add "Morning walk"
python -m wellbeing_journal_analytics --db journal.json habit-check "Morning walk"
python -m wellbeing_journal_analytics --db journal.json goal-add \
  "Average mood 7+" --metric mood --target 7 --deadline 2027-01-31
python -m wellbeing_journal_analytics --db journal.json report --period monthly
```
