# PHASE 2 TEST REPORT — MITS CORPORATE INTELLIGENCE

**Test Window (IST)**: `2026-12-11T09:02:36+05:30` to `2026-12-11T09:19:42+05:30`
**Pipeline Entrypoint**: `backend/pipeline.py`

---

## 1. Source Testing Summary

| Source Tested | Status | Last Successful Fetch (IST) | Raw Records Archived | Errors |
| :--- | :--- | :--- | :---: | :--- |
| **BSE Corporate Announcements** (`api.bseindia.com`) | `CONNECTED` | `2026-12-11T09:19:39+05:30` | `9` | None |
| **NSE RSS Feeds** (`nsearchives.nseindia.com`) | `CONNECTED` | `2026-12-11T09:19:40+05:30` | `4` (non-NAV corporate filings; MF NAVs excluded) | None |
| **SEBI Corporate Filings** (`www.sebi.gov.in/sebirss.xml`) | `CONNECTED` | `2026-12-11T09:19:41+05:30` | `30` | None |
| **NSE Corporate Announcements JSON API** (`www.nseindia.com/api/...`) | `ACCESS RESTRICTED` | — | `0` | Timeout / edge session gating; excluded |
| **MCA Public Information** (`www.mca.gov.in`) | `ACCESS RESTRICTED` | — | `0` | HTTP 403 WAF; excluded |

---

## 2. Pipeline & Idempotency Metrics

- **Total Raw Records Loaded**: `43` (`9` BSE + `4` NSE RSS + `30` SEBI)
- **Normalized Records**: `43` (`0` normalization errors)
- **Cross-Exchange Duplicates Merged**: `2` (`Arisinfra Solutions Limited` and `DiGiSPICE Technologies Limited` matched across NSE RSS and BSE, preserving both PDF URLs under `alternate_sources` and setting `exchange = "NSE & BSE"`)
- **Unique Events Accepted**: `41` (`0` rejected)
- **Idempotency Repeat-Run Result**: `newly_collected_this_run = {bse: 0, nse_rss: 0, sebi: 0}`, `records_accepted = 41` (no duplicate rows created across repeated runs).

---

## 3. Company & Symbol Mapping Completeness

- **Verified against official NSE `EQUITY_L.csv`**: `9` events (including NSE symbol + ISIN)
- **BSE Scrip Code Only**: `3` events (BSE-listed entities not present in `EQUITY_L.csv`, retained cleanly with `bse_code` and `symbol: null`)
- **Unmapped Entities**: `29` events (primarily SEBI enforcement/appeal orders naming individuals or unlisted entities; retained with `mapping_status: "UNMAPPED"` without symbol guessing)

---

## 4. Automated Test Suite Results

- `python tests/validate_schemas.py`: **PASS** (14 demo events, 29 categories, 13 sectors, 6 sources, 26 DOM bindings, responsive breakpoints, WordPress embed parity)
- `python -m unittest tests/test_phase2_pipeline.py -v`: **7/7 tests passed** (`test_ist_timestamp_normalization`, `test_sebi_url_cleanup`, `test_cross_exchange_dedup_and_non_merge`, `test_unmapped_sebi_appeals_do_not_merge`, `test_classifier_contradiction_guardrail`, `test_validator_logs_rejected_records`, `test_published_live_json_if_present`).

---

## 5. Controlled Dashboard Integration Status

- `frontend/assets/js/config.js` and `frontend/assets/js/data-service.js` now support `LOCAL_PUBLISHED` (`?mode=live`) reading `data/published/events/latest.json` and `data/published/metadata/sources.json` while keeping `DEMO` mode as the safe default until Phase 3 approval.
- Note: Live browser screenshot inspection was not executed in this environment (`chrome_devtools` MCP unavailable); schema and DOM-binding compatibility are verified programmatically via `tests/test_phase2_pipeline.py` and `tests/validate_schemas.py`.
