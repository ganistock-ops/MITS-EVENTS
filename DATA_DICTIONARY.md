# DATA DICTIONARY — MITS CORPORATE INTELLIGENCE

All timestamps across the platform use **ISO 8601 with explicit IST offset (`+05:30`)**, e.g. `2026-12-11T18:30:00+05:30`.
All missing or unconfirmed metrics **must** be explicitly represented as `null` in numeric fields and `"DATA NOT VERIFIED"` in display/verification fields—never fabricated.

---

## 1. Event Record Schema (`events/latest.json` & `events/YYYY-MM-DD.json`)

Each dataset file wraps an envelope containing metadata and an `events` array:

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `schema_version` | `string` | Yes | Semantic version of the event payload (e.g. `"1.0.0"`). |
| `dataset_mode` | `string` | Yes | `"DEMO"` in Phase 1; `"LIVE"` in Phase 2+. |
| `notice` | `string` | Yes | Mandatory legal/demo banner text displayed in UI. |
| `generated_at` | `string` (ISO 8601) | Yes | IST timestamp when JSON was generated. |
| `last_data_refresh_at` | `string` (ISO 8601) | Yes | IST timestamp of the latest completed collection/refresh cycle. |
| `events` | `array<EventRecord>` | Yes | Ordered array of normalized corporate event records. |

### `EventRecord` Object

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `event_id` | `string` | Yes | Deterministic unique ID (e.g. `MITS-EVT-20261211-LT-001` or SHA-256 prefix in Phase 2). |
| `is_demo` | `boolean` | Yes | `true` for Phase 1 synthetic schema samples; `false` for verified Phase 2 filings. |
| `company_name` | `string` | Yes | Official listed entity name. |
| `symbol` | `string \| null` | Yes | NSE trading symbol (or BSE scrip ID if NSE-unlisted); `null` if unavailable. |
| `bse_code` | `string \| null` | No | BSE 6-digit scrip code when known. |
| `isin` | `string \| null` | No | ISIN identifier when verified from exchange master. |
| `exchange` | `string` | Yes | `"NSE"`, `"BSE"`, `"NSE & BSE"`, or `"SEBI"`. |
| `sector` | `string` | Yes | One of the 13 MITS sectors (`Banking`, `IT`, `Pharmaceuticals`, `Auto`, `Capital Goods`, `Infrastructure`, `Energy`, `Metals`, `FMCG`, `Telecom`, `Chemicals`, `Realty`, `Others`). |
| `company_profile` | `object \| null` | No | Basic verified profile (`industry`, `market_cap_tier`, `listing_exchange`). Null/fields marked `DATA NOT VERIFIED` if absent. |
| `headline` | `string` | Yes | Concise headline derived faithfully from the original filing. |
| `original_announcement` | `string` | Yes | Verbatim filing summary/text preserved without alteration. |
| `summary` | `string` | Yes | Structured factual summary of the disclosure. |
| `event_category` | `string` | Yes | One of the 29 categories in `config/event_categories.json`. |
| `priority` | `string` | Yes | `"HIGH ATTENTION"`, `"IMPORTANT"`, `"MODERATE"`, or `"LOW PRIORITY"`. |
| `priority_score` | `number` (0–100) | Yes | Deterministic score computed by rule engine. |
| `impact_classification` | `string` | Yes | `"POSITIVE CANDIDATE"`, `"NEGATIVE RISK"`, `"MIXED IMPACT"`, `"DILUTION CHECK"`, `"GOVERNANCE ALERT"`, `"SHAREHOLDER EVENT"`, or `"INFORMATIONAL"`. |
| `event_date` | `string` (`YYYY-MM-DD`) | Yes | Calendar date of the underlying corporate event/action in IST. |
| `published_at` | `string` (ISO 8601) | Yes | Exchange publication timestamp in IST (`+05:30`). |
| `collected_at` | `string` (ISO 8601) | Yes | Timestamp when the collector retrieved the announcement in IST. |
| `source_name` | `string` | Yes | Originating disclosure source (e.g., `"NSE Corporate Announcements"`). |
| `source_url` | `string` | Yes | Direct official URL (`https://...`) to the filing or exchange portal. |
| `facts` | `object` | Yes | Extracted factual metrics (`deal_value`, `order_value`, `revenue_comparison`, `equity_dilution_pct`, `promoter_holding_change`, `financial_exposure`, `execution_timeline`, `counterparty`, `extracted_points`). Missing items explicitly set to `"DATA NOT VERIFIED"`. |
| `high_priority_rationale` | `array<string>` | Yes | Evidence-backed reasons why the event received its priority (never hype-based). |
| `interpretation` | `object` | Yes | Rule-based engine output: `methodology`, `rule_inputs` (array of `{label, value, status}`), `rule_notes`, `what_to_monitor` (array). |
| `positive_factors` | `array<string>` | Yes | Objective potential positive considerations grounded in facts. |
| `risk_factors` | `array<string>` | Yes | Objective potential risk/uncertainty factors grounded in facts. |
| `unverified_fields` | `array<string>` | Yes | Explicit list of material context items not disclosed or `DATA NOT VERIFIED`. |
| `data_verification_status` | `string` | Yes | E.g., `"DEMO_SCHEMA_SAMPLE"`, `"VERIFIED_EXCHANGE_FILING"`, `"PARTIAL_DATA_NOT_VERIFIED"`. |
| `duplicate_group_id` | `string` | Yes | Canonical group identifier linking cross-exchange duplicates (e.g. `DUP-20261211-001`). |
| `last_updated` | `string` (ISO 8601) | Yes | Last validation/update timestamp in IST. |

---

## 2. Manifest Schema (`manifest.json`)

| Field | Type | Description |
| :--- | :--- | :--- |
| `schema_version` | `string` | Schema version (`"1.0.0"`). |
| `product` | `string` | `"MITS CORPORATE INTELLIGENCE"` |
| `dataset_mode` | `string` | `"DEMO"` or `"LIVE"`. |
| `last_updated` | `string` (ISO 8601) | Last successful publish timestamp in IST. |
| `latest_events_path` | `string` | Relative path to `events/latest.json`. |
| `sources_metadata_path` | `string` | Relative path to `metadata/sources.json`. |
| `daily_summary_path` | `string` | Relative path to `summaries/daily.json`. |
| `available_dates` | `array<string>` | Available `YYYY-MM-DD` archive files. |
| `counts` | `object` | `{ total_events, high_attention, important, sources_connected }`. |

---

## 3. Source Monitoring Schema (`metadata/sources.json`)

| Field | Type | Description |
| :--- | :--- | :--- |
| `source_id` | `string` | Unique identifier matching `config/source_registry.json`. |
| `source_name` | `string` | Human-readable source title. |
| `source_type` | `string` | E.g., `"Official Exchange Filing Portal"`, `"Official RSS Feed"`, `"Regulator Disclosure"`. |
| `accessibility_status` | `string` | `"CONNECTED"`, `"NOT CHECKED"`, `"TEMPORARILY UNAVAILABLE"`, `"ACCESS RESTRICTED"`, or `"ERROR"`. |
| `last_successful_fetch` | `string \| null` | ISO 8601 IST timestamp or `null` if not run. |
| `latest_publication_detected` | `string \| null` | ISO 8601 IST timestamp of newest filing seen, or `null`. |
| `records_collected` | `number` | Count of records collected in latest cycle (`0` in Phase 1). |
| `error_status` | `string` | `"NONE"`, `"WARNING"`, or `"ERROR"`. |
| `last_error_message` | `string \| null` | Diagnostic error text or `null`. |
| `phase2_verification_notes` | `string` | Technical/legal verification notes required before Phase 2 activation. |
