# SOURCE ACCESS AUDIT REPORT — MITS-EVENTS PHASE 2

**Audit Timestamp (IST)**: `2026-12-11T09:02:36+05:30`
**Method**: Polite, read-only HTTP inspection (`robots.txt` + public endpoint checks) with zero CAPTCHA solving, zero credential bypassing, and zero anti-bot evasion.

---

## Summary Table

| Source | Audit Status | Access Method | Extractable Fields Verified | Key Constraints / Notes |
| :--- | :--- | :--- | :--- | :--- |
| **BSE Corporate Announcements** | **`VERIFIED ACCESS`** | Official public JSON endpoint (`api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w`) + PDFs (`AttachLive`) | Company (`SLONGNAME`), BSE Code (`SCRIP_CD`), Headline (`NEWSSUB`/`HEADLINE`), Category (`CATEGORYNAME`/`SUBCATNAME`), Timestamp (`DT_TM`), URL (`AttachLive` PDF + `NSURL`) | Requires `Referer: https://www.bseindia.com/` and polite rate limiting; `api.bseindia.com/robots.txt` returns 403 while `AnnSubCategoryGetData` serves HTTP 200 JSON (`8` live rows observed on test). |
| **NSE RSS Feeds** | **`VERIFIED ACCESS`** | Official public XML RSS 2.0 (`nsearchives.nseindia.com/content/RSS/Online_announcements.xml`) + `EQUITY_L.csv` master | Title (Company/Scheme), Description, Publication Timestamp (`pubDate`), PDF `<link>` (when present) | HTTP 200 XML (`197` items observed; majority are Mutual Fund daily NAV notices which must be filtered out to retain equity disclosures). Zero CAPTCHA/login. |
| **SEBI Corporate Filings** | **`VERIFIED ACCESS`** | Official public XML RSS 2.0 (`www.sebi.gov.in/sebirss.xml`) | Title, Description, Publication Date (`pubDate`), Official SEBI URL (`link`) | `robots.txt` HTTP 200 (`Allow: /`); RSS HTTP 200 (`30` items observed). Some `<link>` attributes contain a duplicated `https://www.sebi.gov.in/https://` prefix requiring URL normalization. |
| **NSE Corporate Announcements (JSON API)** | **`ACCESS RESTRICTED`** | `www.nseindia.com/api/corporate-announcements` | Not retrieved | `robots.txt` HTTP 200 (`Allow: /`), but stateless API requests time out due to edge/Akamai session gating. **Not used** directly; NSE coverage uses verified **NSE RSS Feeds** instead. |
| **MCA Public Information** | **`ACCESS RESTRICTED`** | `www.mca.gov.in` | Not retrieved | HTTP 403 Akamai WAF block on `robots.txt` and portal pages. **Not used** per strict anti-bot compliance policy. |

---

## Detailed Compliance Findings

1. **BSE Corporate Announcements (`VERIFIED ACCESS`)**
   - **Publicly accessible**: Yes, unauthenticated JSON.
   - **Fields available**: Date, IST timestamp (`DT_TM`), company name, BSE scrip code (`SCRIP_CD`), headline, category/subcategory, PDF attachment (`ATTACHMENTNAME`), and stock page (`NSURL`).
   - **Rate-limit policy**: Collector enforces polite `>= 0.75s` delay between page requests and pagination cap.

2. **NSE RSS Feeds (`VERIFIED ACCESS`)**
   - **Publicly accessible**: Yes, standard RSS 2.0 XML on `nsearchives.nseindia.com`.
   - **Fields available**: Company name (`<title>`), announcement summary (`<description>`), IST publication timestamp (`<pubDate>`), and official PDF URL (`<link>`).
   - **Symbol extraction**: Resolved deterministically via official NSE `EQUITY_L.csv` (`https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv`, HTTP 200 verified).

3. **SEBI Corporate Filings (`VERIFIED ACCESS`)**
   - **Publicly accessible**: Yes (`robots.txt` permits, RSS HTTP 200).
   - **Fields available**: Order/enforcement/circular title, description, publication date (`+0530`), and official PDF/HTML link.
   - **Scope**: Primarily regulatory/enforcement orders; company mapping is conservative (unmapped entities retained as `UNMAPPED` without guessing symbols).

4. **Blocked / Restricted Sources (Excluded from Automated Collection)**
   - **NSE Direct JSON API (`www.nseindia.com/api/...`)**: `ACCESS RESTRICTED` — edge timeout without browser session cookies.
   - **MCA Portal (`www.mca.gov.in`)**: `ACCESS RESTRICTED` — HTTP 403 WAF block.
   - Neither source is scraped or bypassed.
