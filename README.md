# MITS CORPORATE INTELLIGENCE (`MITS 360°`)

> **Decode. Decide. Dominate.**

An institutional-grade, zero-cost, transparent Indian Stock Market Corporate News & Event Intelligence Platform for **MITS 360°**, powered by official public exchange/regulator disclosures, deterministic Python rule-based analysis, automated GitHub Actions publishing, and a standalone WordPress-compatible frontend.

**Public Repository:** `https://github.com/ganistock-ops/MITS-EVENTS`  
**Live Status:** **Phase 1–3 Complete & Operational** (Twice Daily: `18:30 IST / 13:00 UTC` & `00:00 IST / 18:30 UTC` via GitHub Actions)

---

## Live Public JSON Endpoints

The MITS 360° WordPress frontend consumes validated, read-only JSON directly from GitHub Raw:

| Artifact | Public Endpoint | Purpose |
| :--- | :--- | :--- |
| **Manifest** | `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/manifest.json` | Latest publish timestamp (IST), available archive dates, and validated event counts |
| **Latest Events** | `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/events/latest.json` | Rolling window of eligible listed-company announcements |
| **Daily Archive** | `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/events/YYYY-MM-DD.json` | Immutable daily snapshots preserved per IST date |
| **Daily Summaries** | `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/summaries/daily.json` | Eligible KPI totals, priority/impact breakdown, sector counts, and top event IDs |
| **Source Monitoring** | `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/metadata/sources.json` | Per-source health, last successful fetch, and retrieved/eligible/held counts |

---

## Core Architecture & Principles

1. **Zero Paid Dependencies**: No paid market data feeds, no OpenAI/Gemini/LLM APIs, and no paid third-party intelligence APIs.
2. **Verified Public Sources (`SOURCE_AUDIT_REPORT.md`)**:
   - **BSE Corporate Announcements** (`VERIFIED ACCESS` — public JSON + `AttachLive` PDFs)
   - **NSE RSS Feeds** (`VERIFIED ACCESS` — `Online_announcements.xml` + `EQUITY_L.csv` official master)
   - **SEBI Corporate Filings** (`VERIFIED ACCESS` — `sebirss.xml` official RSS feed)
   - **NSE Stateless JSON API & MCA Portal** (`ACCESS RESTRICTED` — excluded per non-bypass compliance policy)
3. **Production Eligibility & Review Queue**: Only verified listed-company filings (`VERIFIED_NSE_MASTER` or `BSE_SCRIP_ONLY` with traceable official source URLs) enter the main feed; unmapped or individual SEBI enforcement items are held cleanly in `data/processed/review_queue.json` (private, gitignored).
4. **Deterministic Rule-Based Intelligence**: Transparent scoring and inputs defined in `config/classification_rules.json` and `backend/analyzers/rule_engine.py`. Missing fields explicitly display `DATA NOT VERIFIED`. No BUY/SELL advice.
5. **Strict Project Isolation**: Independent of all existing MITS 360° production systems (Momentum Survival Engine, Market Intelligence, Sector Rotation, EOD Bhavcopy ingestion, and stock scanners).
6. **Public/Private Data Separation**: `.gitignore` strictly excludes `data/raw/`, `data/processed/`, `data/published/`, logs, and `.env` from version control.

---

## Repository Structure

```text
MITS-EVENTS/
├── manifest.json                      # Live publication manifest
├── events/
│   ├── latest.json                    # Live rolling eligible events
│   └── YYYY-MM-DD.json                # Preserved daily snapshots
├── summaries/
│   └── daily.json                     # Live daily KPI & sector summaries
├── metadata/
│   └── sources.json                   # Live source health telemetry
├── .github/workflows/
│   └── mits-events-daily.yml          # Daily 13:00 UTC (6:30 PM IST) automation
├── backend/
│   ├── pipeline.py                    # End-to-end collection -> filter -> publish runner
│   ├── collectors/                    # BSE, NSE RSS, SEBI, MCA stub, audit scripts
│   ├── normalizers/                   # IST timestamps, official EQUITY_L mapper, cross-exchange dedup
│   ├── classifiers/                   # 29-category deterministic classifier with contradiction guardrails
│   ├── analyzers/                     # Transparent rule-based priority & impact engine
│   ├── validators/                    # Schema quality gate & production eligibility filter
│   └── publishers/                    # Atomic JSON writer with historical & empty-run protection
├── config/
│   ├── event_categories.json          # 13 sectors & 29 corporate event categories
│   ├── source_registry.json           # Source registry metadata
│   ├── classification_rules.json      # Rule engine scoring bands & impact taxonomy
│   └── company_sectors.json           # Verified sector lookup table
├── frontend/
│   ├── index.html                     # Standalone institutional terminal UI
│   ├── assets/                        # Scoped CSS, modular JS (config, data-service, engine-utils, app)
│   ├── demo-data/                     # Development DEMO dataset (never mixed with live data)
│   └── wordpress/
│       └── mits-events-embed.html     # Self-contained WordPress embed (DATA_MODE: GITHUB_JSON)
├── tests/
│   ├── build_wp_embed.py              # Rebuilds WordPress embed from modular frontend sources
│   ├── validate_schemas.py            # Validates configs, demo parity, and DOM bindings
│   ├── test_phase2_pipeline.py        # Unit tests for normalization, dedup, classifier, validator
│   └── test_phase3_pipeline.py        # Unit tests for eligibility filter, atomic publisher, failure modes
└── docs/
    └── WORDPRESS_EMBED_GUIDE.md       # WordPress Custom HTML deployment instructions
```

---

## WordPress Deployment (`MITS 360°`)

Deploy `frontend/wordpress/mits-events-embed.html` into a **Custom HTML** block on a Full-Width WordPress page. It is pre-configured with `DATA_MODE: "GITHUB_JSON"`, `GITHUB_BASE_URL: "https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main"`, and `FALLBACK_TO_DEMO_ON_ERROR: false` so live data outages display an explicit error rather than silently showing demo data. See [docs/WORDPRESS_EMBED_GUIDE.md](docs/WORDPRESS_EMBED_GUIDE.md) for details.

---

## Local Validation & Pipeline Execution

```powershell
# Run full live pipeline locally (writes private data/raw & data/processed + public JSON)
python backend/pipeline.py

# Rebuild WordPress embed from modular frontend sources
python tests/build_wp_embed.py

# Run all validation and unit tests
python tests/validate_schemas.py
python -m unittest tests/test_phase2_pipeline.py tests/test_phase3_pipeline.py -v
```
