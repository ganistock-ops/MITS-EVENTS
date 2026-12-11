# SOURCE REGISTRY — PLANNED PUBLIC DATA SOURCES

> [!IMPORTANT]
> **Phase 1 Policy**: No live network probing, scraping, or automated retrieval has been executed yet. All sources below intentionally carry status `NOT CHECKED` until Phase 2 verification tests pass without violating access controls, CAPTCHAs, or Terms of Use.

---

## 1. Planned Public Sources

| Source ID | Source Name | Source Type | Phase 1 Status | Primary Verification Gate for Phase 2 |
| :--- | :--- | :--- | :--- | :--- |
| `nse-announcements` | **NSE Corporate Announcements** | Official Exchange Filing Portal | `NOT CHECKED` | Verify public JSON/RSS accessibility, session/cookie requirements, rate limits, and non-blocking HTTP access without bypassing anti-bot controls. |
| `nse-rss` | **NSE RSS Feeds** | Official Exchange RSS Feed | `NOT CHECKED` | Confirm active RSS feed URLs, update cadence, XML schema stability, and permissible automated polling interval. |
| `bse-announcements` | **BSE Corporate Announcements** | Official Exchange Filing Portal | `NOT CHECKED` | Verify public corporate announcement endpoints/pages, pagination, PDF attachment URLs, and polite rate limits. |
| `sebi-filings` | **SEBI Corporate Filings** | Regulator Disclosure Portal | `NOT CHECKED` | Verify public regulatory orders, SAST/PIT disclosures, and open RSS/HTML listings under SEBI public access terms. |
| `mca-public` | **MCA Public Information** | Ministry Registry (Public Info) | `NOT CHECKED` | Assess whether non-CAPTCHA public company master/charge metadata is accessible reliably; otherwise defer or mark `ACCESS RESTRICTED`. |
| `company-disclosures` | **Other Verified Public Company Disclosures** | Issuer Investor-Relations Filings | `NOT CHECKED` | Optional fallback/cross-check strictly from official listed company IR press releases when linked in exchange filings. |

---

## 2. Source Status Definitions

1. **`CONNECTED`**: An automated Phase 2 test request succeeded cleanly, returned valid parseable disclosures, and complied with rate limits and public access rules.
2. **`NOT CHECKED`**: Default Phase 1 state; no live retrieval has been attempted.
3. **`TEMPORARILY UNAVAILABLE`**: Endpoint returned 5xx, timeout, or scheduled maintenance during the last check.
4. **`ACCESS RESTRICTED`**: Source enforces login, paywall, CAPTCHA, or anti-bot blocking (never bypassed; report and design an approved alternative).
5. **`ERROR`**: Unexpected schema change, malformed payload, or parser failure.

---

## 3. Phase 2 Pre-Collector Verification Checklist

Before enabling any collector in `backend/collectors/`, verify and document:
- [ ] **Public Accessibility**: Accessible without paid subscription or private credentials.
- [ ] **Automated Retrieval Permission**: Complies with `robots.txt` and Terms of Service.
- [ ] **Reliability**: Consistent response format without frequent structural breakage.
- [ ] **Rate Limits**: Polite request throttling, caching, and exponential backoff implemented.
- [ ] **Redistribution Rules**: Fact extraction + linking back to official source URLs is permitted (never mirror copyrighted third-party editorial articles).
- [ ] **Anti-Bot Compliance**: Zero CAPTCHA solving, zero header spoofing, zero access-control bypass.
