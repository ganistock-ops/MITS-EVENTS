# Data Storage Layout (Phase 2 Target)

- `raw/`: Immutable raw exchange/regulator disclosures (retained locally, never committed to public GitHub data repo).
- `processed/`: Normalized, deduplicated, and rule-scored intermediate records.
- `published/`: Sanitized public JSON artifacts (`manifest.json`, `events/latest.json`, `events/YYYY-MM-DD.json`, `summaries/daily.json`, `metadata/sources.json`).

In **Phase 1**, these directories remain empty; the frontend reads solely from `frontend/demo-data/`.
