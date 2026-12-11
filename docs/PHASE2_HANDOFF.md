# Phase 2 Handoff & Approval Checklist

Before activating any collector or scheduler in Phase 2:

1. **Explicit User Approval**: Confirm Phase 1 UI, taxonomy, schema, and WordPress embed meet MITS 360° standards.
2. **Source Audit**: Run manual read-only checks against NSE, BSE, SEBI, and MCA public endpoints to confirm public access, rate limits, and absence of CAPTCHA/anti-bot barriers (`SOURCE_REGISTRY.md`).
3. **Symbol & Sector Master**: Establish a clean, static, exchange-verified NSE/BSE company-to-sector mapping file inside `config/` (without modifying existing MITS 360° EOD/Bhavcopy systems).
4. **Rule Threshold Calibration**: Review materiality thresholds in `config/classification_rules.json` (e.g., Order-to-Revenue %, Equity Dilution %, Promoter Stake Δ %).
5. **Dedicated GitHub Repo Setup**: Provision a separate public data repo for `manifest.json`, `events/`, `summaries/`, and `metadata/sources.json`.
6. **Schedule Verification**: Confirm daily `6:30 PM IST` (`13:00 UTC`) idempotent workflow and source-level failure reporting.
