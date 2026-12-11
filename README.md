# MITS CORPORATE INTELLIGENCE (`MITS 360°`)

> **Decode. Decide. Dominate.**

An institutional-grade, zero-cost, transparent Indian Stock Market Corporate News & Event Intelligence Platform designed for **MITS 360°**.

> [!IMPORTANT]
> **Phase 1 Status — UI & Architecture Foundation Only**
> This workspace currently operates strictly in **DEMO MODE** using illustrative sample records (`frontend/demo-data/events-demo.json`). Live exchange scraping, production data pipelines, and scheduled automation are intentionally **not** enabled in Phase 1.

---

## Core Principles

1. **Zero Paid Dependencies**: No paid market data feeds, no OpenAI/Gemini/LLM APIs, and no paid third-party intelligence APIs.
2. **Deterministic Rule-Based Intelligence**: Transparent scoring, inputs, and classification rules stored in `config/classification_rules.json`.
3. **Strict Project Isolation**: Independent of all existing MITS 360° production systems (Momentum Survival Engine, Market Intelligence, Sector Rotation, EOD Bhavcopy ingestion, and stock scanners).
4. **Source Traceability & Non-Advisory Stance**: Every event preserves its original exchange headline, announcement text, source URL, and IST publication timestamps. Missing inputs are explicitly marked `DATA NOT VERIFIED`. No BUY/SELL recommendations are generated.
5. **WordPress-Ready Delivery**: Runs cleanly as a standalone dark fintech terminal (`frontend/index.html`) or as a self-contained WordPress Custom HTML embed (`frontend/wordpress/mits-events-embed.html`) reading static JSON published via GitHub.

---

## Project Structure

```text
MITS-EVENTS/
├── README.md                          # Project overview, quick preview, and boundaries
├── PROJECT_ARCHITECTURE.md            # End-to-end system, pipeline, GitHub & WordPress architecture
├── DATA_DICTIONARY.md                 # Complete JSON schemas for events, manifest, summaries, and sources
├── SOURCE_REGISTRY.md                 # Planned public sources, legal/technical checks, and status definitions
├── ROADMAP.md                         # Phased implementation roadmap (Phase 1 -> Phase 4)
│
├── config/
│   ├── event_categories.json          # Expandable 29+ corporate event category definitions
│   ├── source_registry.json           # Source registry metadata and Phase 1 NOT CHECKED states
│   └── classification_rules.json      # Transparent deterministic scoring & impact classification rules
│
├── frontend/
│   ├── index.html                     # Standalone institutional terminal UI
│   ├── assets/
│   │   ├── css/styles.css             # Dark fintech terminal styles & responsive breakpoints
│   │   ├── js/
│   │   │   ├── config.js              # Endpoint & demo/GitHub JSON configuration
│   │   │   ├── data-service.js        # Safe JSON loader, IST time formatters & state handling
│   │   │   ├── engine-utils.js        # Dynamic KPI calculations, filtering & sector aggregation
│   │   │   └── app.js                 # UI views, modal detail drawer & responsive interactions
│   │   └── images/
│   │       └── mits-logo.svg          # MITS 360° vector emblem
│   ├── demo-data/
│   │   ├── events-demo.json           # Illustrative Phase 1 demo dataset (clearly stamped DEMO)
│   │   ├── sources-demo.json          # Planned source monitoring status records (NOT CHECKED)
│   │   └── manifest-demo.json         # Sample GitHub publishing manifest
│   └── wordpress/
│       └── mits-events-embed.html     # Self-contained WordPress-compatible deployment HTML
│
├── backend/                           # Phase 2 Python module scaffolds (inactive in Phase 1)
│   ├── __init__.py
│   ├── collectors/
│   ├── normalizers/
│   ├── classifiers/
│   ├── analyzers/
│   ├── validators/
│   └── publishers/
│
├── data/                              # Local pipeline data directories (gitignored raw/processed in Phase 2)
│   ├── raw/
│   ├── processed/
│   └── published/
│
├── tests/
│   ├── validate_schemas.py            # Validates config JSONs, demo dataset & WordPress embed parity
│   └── build_wp_embed.py              # Builds/verifies self-contained WordPress HTML from frontend sources
│
└── docs/
    ├── WORDPRESS_EMBED_GUIDE.md       # Step-by-step MITS 360° WordPress deployment instructions
    └── PHASE2_HANDOFF.md              # Checklist & approval gates before enabling live collectors
```

---

## Local Preview (Phase 1)

Because browsers restrict `fetch()` on `file://` URLs, serve `frontend/` via Python's built-in HTTP server for local preview:

```powershell
cd c:\Users\ganis\Desktop\MITS-EVENTS\frontend
python -m http.server 8080
```

Then open `http://localhost:8080` in your browser.
To preview the self-contained WordPress embed directly without a server, open `frontend/wordpress/mits-events-embed.html` or embed it inside a WordPress Custom HTML block.

---

## Validation

Run the Phase 1 schema & integrity checks from the workspace root:

```powershell
python tests/validate_schemas.py
```
