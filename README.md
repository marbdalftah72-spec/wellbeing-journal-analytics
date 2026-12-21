# Wellbeing Journal Analytics

A runnable, local-first analytics platform for personal wellbeing
journals. Record daily entries — mood, energy, stress, sleep, activities,
habits, gratitude, tags and free-text reflections — then explore trends,
correlations, streaks, goals and generated reports. Everything runs offline
with the Python standard library only; your journal never leaves your machine.

> This project is a journaling and self-reflection tool. It does not provide
> medical advice, diagnosis or treatment.

## Features

- **Journal core** — dated entries with mood / energy / stress scores (1–10),
  sleep duration and quality, activities, habits, gratitude items, tags,
  weather, location label and free-text notes.
- **Validation** — strict, field-level validation with clear error messages
  for every record type (entries, goals, habits, sleep records).
- **Persistence** — atomic JSON storage with schema versioning, backups,
  corruption detection and an in-memory repository for testing.
- **Analytics engine**
  - Descriptive statistics (mean, median, mode, variance, percentiles).
  - Rolling averages, exponential smoothing, linear trend / regression.
  - Pearson and Spearman correlations (e.g. sleep vs. next-day mood).
  - Streaks, consistency scores, weekday / monthly patterns.
  - Tag and activity impact analysis (which activities coincide with
    higher mood).
- **Sentiment analysis** — a transparent lexicon-based scorer for reflection
  text, with negation handling and keyword extraction.
- **Habits subsystem** — habit definitions, daily check-ins, completion
  rates, current/longest streaks and habit strength scoring.
- **Sleep subsystem** — sleep debt, regularity (bedtime variance),
  quality trends and sleep–mood lag analysis.
- **Goals subsystem** — measurable goals with targets, deadlines, progress
  tracking, pace projection and status classification.
- **Search & filtering** — composable query objects: date ranges, score
  ranges, tags, activities, full-text search, sorting and pagination.
- **Reporting** — weekly / monthly / yearly summaries rendered as Markdown,
  plain text, CSV or a self-contained HTML page.
- **Import / export** — JSON, CSV and Markdown export; JSON and CSV import
  with per-row error reporting.
- **Reminders logic** — pure scheduling rules (daily, weekday, interval)
  that compute the next journaling prompt time; no background processes.
- **Two interfaces**
  - A command-line interface (`python -m wellbeing_journal_analytics ...`).
  - An API-like facade (`WellbeingAPI`) that mirrors a REST resource model
    in-process, returning plain dictionaries — easy to wrap in any web
    framework later.

## Quick start

Requires Python 3.10+. No third-party dependencies.

```bash
cd project99-wellbeing-journal-analytics

# Create a journal and add entries
python -m wellbeing_journal_analytics --db journal.json init
python -m wellbeing_journal_analytics --db journal.json add \
  --date 2026-12-20 --mood 8 --energy 7 --stress 3 \
  --sleep-hours 7.5 --sleep-quality 8 \
  --activities walk,reading --tags calm,family \
  --gratitude "morning coffee" --notes "A calm and productive day."

# Explore
python -m wellbeing_journal_analytics --db journal.json list
python -m wellbeing_journal_analytics --db journal.json stats
python -m wellbeing_journal_analytics --db journal.json trends --field mood --window 7
python -m wellbeing_journal_analytics --db journal.json correlate --x sleep_hours --y mood
python -m wellbeing_journal_analytics --db journal.json report --period monthly --format markdown
python -m wellbeing_journal_analytics --db journal.json export --format csv --out journal.csv
```

Seed a realistic demo journal (90 days of synthetic data):

```bash
python examples/seed_demo.py demo.json
python -m wellbeing_journal_analytics --db demo.json report --period monthly
```

## Python API

```python
from wellbeing_journal_analytics import WellbeingAPI

api = WellbeingAPI("journal.json")
api.create_entry({
    "date": "2026-12-20", "mood": 8, "energy": 7, "stress": 3,
    "sleep_hours": 7.5, "sleep_quality": 8,
    "activities": ["walk", "reading"], "tags": ["calm"],
    "notes": "A calm and productive day.",
})
print(api.summary())                       # counts + averages
print(api.trends(field="mood", window=7))  # rolling average series
print(api.correlation("sleep_hours", "mood"))
print(api.report(period="weekly", format="markdown")["content"])
```

## Project layout

```
wellbeing_journal_analytics/
  __init__.py      public exports, version
  __main__.py      `python -m wellbeing_journal_analytics`
  exceptions.py    typed error hierarchy
  config.py        configuration dataclass + validation
  utils.py         date helpers, clamping, slugify, chunking
  models.py        JournalEntry, Goal, Habit, HabitCheckIn, SleepRecord
  validation.py    field validators producing structured errors
  storage.py       JSON file store (atomic writes, backups) + memory store
  statistics.py    descriptive stats, regression, correlation, smoothing
  sentiment.py     lexicon sentiment + keyword extraction
  analytics.py     trends, patterns, tag/activity impact, consistency
  habits.py        habit tracking, streaks, strength
  sleep.py         sleep debt, regularity, lag analysis
  goals.py         goal progress, pace, projection
  search.py        composable entry queries
  reminders.py     prompt scheduling rules
  reports.py       weekly/monthly/yearly report builders + renderers
  exporters.py     JSON / CSV / Markdown export
  importers.py     JSON / CSV import with row errors
  api.py           WellbeingAPI facade
  cli.py           argparse command-line interface
tests/             unittest suite (50+ tests)
docs/              architecture, API, CLI, data model, privacy
examples/          demo data seeder
```

## Running tests

```bash
python -m unittest discover -s tests -v
```

## Documentation

- [Architecture](docs/architecture.md)
- [API reference](docs/api.md)
- [CLI reference](docs/cli.md)
- [Data model](docs/data-model.md)
- [Privacy & data ownership](docs/privacy.md)

## Design principles

1. **Local-first** — one JSON file you own; no accounts, no network.
2. **Stdlib only** — runs anywhere Python 3.10+ runs.
3. **Transparent analytics** — every metric is a documented, testable
   function; no black boxes.
4. **Validated at the boundary** — bad data is rejected with field-level
   errors before it can corrupt a journal.
5. **Composable** — subsystems (habits, sleep, goals, sentiment) work
   standalone and through the unified API/CLI.

## License

MIT — see [LICENSE](LICENSE).


---

## 🖼️ Project Snapshot

![Wellbeing Journal Analytics cover](https://capsule-render.vercel.app/api?type=waving&color=0:0f2027,50:203a43,100:2c5364&height=160&section=header&text=Wellbeing%20Journal&fontSize=38&fontColor=ffffff&animation=fadeIn)

![Wellbeing Journal Analytics repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=wellbeing-journal-analytics&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [💼 LinkedIn](https://www.linkedin.com/in/ammar-abdelfttah-4279b0325/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)
