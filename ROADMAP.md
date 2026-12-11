# ROADMAP — MITS CORPORATE INTELLIGENCE (`MITS 360°`)

## Phase 1 — Foundation, Architecture & Terminal UI (Current Phase)
- [x] Establish isolated `MITS-EVENTS` project structure.
- [x] Author architecture, data dictionary, source registry, and WordPress deployment guides.
- [x] Define expandable 29-category taxonomy and deterministic rule-based classification config.
- [x] Build realistic, clearly labeled **DEMO DATA** matching target JSON contracts.
- [x] Deliver institutional dark fintech frontend (`Dashboard`, `All Corporate Events`, `High Impact Events`, `Sector Intelligence`, `Source Monitoring`, `Event Detail Modal`).
- [x] Deliver self-contained WordPress-compatible HTML (`frontend/wordpress/mits-events-embed.html`) ready for GitHub JSON switchover.
- [x] Verify responsive layout across `360px`, `390px`, `768px`, `1366px`, and `1920px`.

## Phase 2 — Source Verification, Collectors & Rule Engine (Awaiting Approval)
- [ ] Audit each planned source (`NSE`, `BSE`, `SEBI`, `MCA`) for public access, rate limits, and ToS compliance.
- [ ] Implement compliant Python collectors in `backend/collectors/` with `data/raw/` archival.
- [ ] Implement UTF-8 / IST normalizer, cross-exchange deduplicator (`duplicate_group_id`), and NSE/BSE symbol-sector mapper.
- [ ] Implement deterministic rule-based analyzers (Order-to-Revenue, Equity Dilution, Promoter Stake Δ, M&A, Governance/Regulatory) using `config/classification_rules.json`.
- [ ] Implement strict JSON schema validator and zero-fabrication guardrails in `backend/validators/`.

## Phase 3 — GitHub Publishing & Daily 6:30 PM IST Automation
- [ ] Create dedicated public `MITS-EVENTS` GitHub data repository (`manifest.json`, `events/latest.json`, `events/YYYY-MM-DD.json`, `summaries/daily.json`, `metadata/sources.json`).
- [ ] Configure idempotent daily GitHub Actions workflow (`18:30 IST` Mon–Fri + manual dispatch).
- [ ] Point `window.MITS_EVENTS_CONFIG.GITHUB_BASE_URL` in the WordPress embed to the live GitHub raw/CDN endpoint and switch `DATA_MODE` from `"DEMO"` to `"GITHUB_JSON"`.

## Phase 4 — Intelligence Refinements (Zero Paid APIs)
- [ ] Verified financial baseline enrichment (public exchange XBRL / audited annual revenue lookup for accurate Order-to-Revenue & Dilution materiality ratios).
- [ ] Historical event timeline per symbol (linking repeat orders, pledge changes, and regulatory follow-ups).
- [ ] Watchlist filtering & client-side localStorage saved views for MITS 360° visitors.
