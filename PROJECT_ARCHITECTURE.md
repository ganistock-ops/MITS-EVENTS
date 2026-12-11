# PROJECT ARCHITECTURE — MITS CORPORATE INTELLIGENCE

## 1. Architectural Vision

**MITS Corporate Intelligence** (`MITS 360°`) is a decoupled, static-first corporate announcement intelligence platform. Rather than running an expensive always-on backend or calling paid AI/data APIs from user browsers, all heavy collection, deduplication, and deterministic rule analysis will run once daily in batch (Phase 2) and publish immutable, validated JSON artifacts to a dedicated GitHub repository. The MITS 360° WordPress frontend fetches those static JSON files directly from GitHub (`raw.githubusercontent.com` or GitHub Pages / jsDelivr CDN).

---

## 2. Strict Project Boundaries

This system is completely isolated inside `MITS-EVENTS/`:
- **No shared runtime or database** with the MITS Momentum Survival Engine, Market Intelligence system, Sector Rotation engine, EOD Bhavcopy ingestion, or stock scanners.
- **No duplicate Bhavcopy / OHLCV pipeline**: MITS-EVENTS focuses exclusively on corporate announcements, filings, regulatory disclosures, and governance/business events.
- **No browser-side secrets or paid calls**: Zero API keys in frontend JS, zero WordPress database writes for event display.

---

## 3. End-to-End Pipeline Architecture (Phase 2 Target)

```text
PUBLIC DATA SOURCES (NSE, BSE, SEBI, MCA Public Disclosures)
        │
        ▼
[1] SOURCE COLLECTORS (backend/collectors/)
        │  - Respect rate limits, official endpoints, robots/ToS
        │  - Record per-source health & error telemetry
        ▼
[2] RAW ANNOUNCEMENT STORAGE (data/raw/YYYY-MM-DD/)
        │  - Immutable raw payloads retained locally / privately (never pushed to public repo)
        ▼
[3] DATA NORMALIZATION (backend/normalizers/)
        │  - UTF-8 cleanup, IST (Asia/Kolkata) ISO 8601 timestamp normalization
        │  - Preserve verbatim headline & original_announcement text
        ▼
[4] DUPLICATE DETECTION (backend/normalizers/)
        │  - Cross-exchange matching (NSE + BSE filings for same event)
        │  - Assign stable duplicate_group_id & retain canonical + alternate source links
        ▼
[5] COMPANY & SYMBOL MAPPING (backend/normalizers/)
        │  - Map NSE symbol, BSE scrip code, ISIN, and standardized MITS 13-sector taxonomy
        ▼
[6] EVENT CLASSIFICATION (backend/classifiers/)
        │  - Map announcements to the 29 expandable event categories (config/event_categories.json)
        │  - Filter out routine noise (e.g., closure of trading window boilerplate unless material)
        ▼
[7] RULE-BASED IMPACT ANALYSIS (backend/analyzers/)
        │  - Deterministic scoring from config/classification_rules.json
        │  - Compute Order/Revenue ratio, Equity Dilution %, Promoter Stake Δ only when verified inputs exist
        │  - Output transparent inputs + methodology; tag missing values "DATA NOT VERIFIED"
        ▼
[8] DATA VALIDATION (backend/validators/)
        │  - JSON Schema enforcement, URL integrity check, zero-fabrication & non-advisory guardrails
        ▼
[9] JSON GENERATION (data/published/)
        │  - manifest.json, events/latest.json, events/YYYY-MM-DD.json, summaries/daily.json, metadata/sources.json
        ▼
[10] GITHUB PUBLISHING (backend/publishers/)
        │  - Idempotent commit to dedicated public MITS-EVENTS data repo (Daily 6:30 PM IST via GitHub Actions or local runner)
        ▼
[11] WORDPRESS FRONTEND (frontend/wordpress/mits-events-embed.html)
        │  - Fetches manifest.json + events/latest.json + metadata/sources.json
        │  - Renders terminal UI safely via DOM escaping
```

---

## 4. Frontend Architecture

The frontend is built with **zero framework lock-in** (semantic HTML5, modular CSS3 custom properties, and clean ES modules / IIFE-wrapped WordPress bundle):

- **`frontend/index.html`**: Standalone multi-view institutional terminal (`Dashboard`, `All Corporate Events`, `High Impact Events`, `Sector Intelligence`, `Source Monitoring`, plus `Event Detail Modal`).
- **`frontend/assets/css/styles.css`**: Dark fintech design tokens (`#070B12` canvas, `#0D131F` elevated surface, `#1E293B` hairlines, tabular numbers, mobile-first breakpoints tested across `360px`, `390px`, `768px`, `1366px`, `1920px`).
- **`frontend/assets/js/config.js`**: Holds `DATA_MODE` (`"DEMO"` in Phase 1, `"GITHUB_JSON"` in Phase 2), placeholder `GITHUB_BASE_URL`, refresh metadata, and category/sector taxonomies.
- **`frontend/assets/js/data-service.js`**: Handles fetching JSON with loading/empty/error states, strict URL sanitization (`https:`/`http:` only), IST timestamp formatting, and schema normalization.
- **`frontend/assets/js/engine-utils.js`**: Pure functions for computing dynamic dashboard KPIs, priority/impact badge metadata, search/multi-facet filtering, and sector aggregations.
- **`frontend/assets/js/app.js`**: View router, responsive drawer/collapsible filters, table-to-card mobile adaptation, and XSS-safe DOM rendering.
- **`frontend/wordpress/mits-events-embed.html`**: Self-contained single-file deliverable for WordPress Custom HTML blocks, scoped under `#mits-events-app` so host WordPress themes cannot override layout or typography.

---

## 5. GitHub Publishing Layout (Dedicated Data Repository — Phase 2)

When Phase 2 is approved, a separate dedicated GitHub repository (e.g., `mits360-events-data`) will expose **only** sanitized public JSON outputs:

```text
<dedicated-mits-events-data-repo>/
├── manifest.json                 # Latest publication pointer, schema version, IST timestamps, record counts
├── events/
│   ├── latest.json               # Rolling active window (e.g., last 7–30 trading days)
│   └── YYYY-MM-DD.json           # Immutable daily snapshot per IST trading date
├── summaries/
│   └── daily.json                # Pre-computed daily sector & priority counts for quick checks
└── metadata/
    └── sources.json              # Per-source health, last fetch, latest filing timestamp, errors
```

**Security & Hygiene Guarantees**:
- Raw scraped HTML/PDF blobs (`data/raw/`) are **never** committed to the public data repo.
- GitHub Actions tokens / PATs live only in encrypted repository secrets, never in frontend files.
- Idempotency key: deterministic `event_id` + `duplicate_group_id` prevents duplicate records across re-runs.

---

## 6. Daily Automation Design (Target: 6:30 PM IST)

- **Trigger**: Scheduled cron (`0 13 * * 1-5` UTC = `18:30 IST` Mon–Fri, plus optional Saturday catch-up if exchanges publish weekend filings) with manual `workflow_dispatch`.
- **Idempotency**: Re-running at 7:00 PM IST recomputes deterministic `event_id` hashes and updates existing date snapshots without duplicating rows.
- **Partial Failure Isolation**: If BSE succeeds and NSE is `TEMPORARILY UNAVAILABLE`, `metadata/sources.json` reports individual source statuses truthfully while still publishing verified BSE records.
