# Changelog

## 0.1.0 — 2026-12-20

- Initial release of Explore
python -m wellbeing_journal_analytics --db journal.json list
python -m wellbeing_journal_analytics --db journal.json stats
python -m wellbeing_journal_analytics --db journal.json trends --field mood --window 7
python -m wellbeing_journal_analytics --db journal.json correlate --x sleep_hours --y mood
python -m wellbeing_journal_analytics --db journal.json report --period monthly --format markdown
python -m wellbeing_journal_analytics --db journal.json export --format csv --out journal.csv
```: source, tests, docs and examples (Python standard library only).
