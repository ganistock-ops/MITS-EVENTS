"""Data Normalization Engine for BSE, NSE RSS, and SEBI disclosures."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
import html
import re

from .company_mapper import CompanyMapper


IST = ZoneInfo("Asia/Kolkata")


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    unescaped = html.unescape(str(text))
    unescaped = unescaped.replace("''", '"').replace("\r\n", " ").replace("\n", " ")
    return re.sub(r"\s+", " ", unescaped).strip()


def validate_url(url: str | None) -> str | None:
    if not url:
        return None
    u = str(url).strip()
    if u.startswith("https://www.sebi.gov.in/https://"):
        u = "https://" + u[len("https://www.sebi.gov.in/https://") :]
    try:
        parsed = urlparse(u)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            return u
    except Exception:
        return None
    return None


def normalize_timestamp_ist(raw_ts: str | None) -> tuple[str | None, str | None, bool]:
    """Return (iso_ist_timestamp, event_date_yyyy_mm_dd, time_precision_verified)."""
    if not raw_ts:
        return None, None, False
    ts = raw_ts.strip()

    # 1. BSE ISO naive format: 2026-12-11T08:47:41.293
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(ts, fmt).replace(tzinfo=IST)
            return dt.replace(microsecond=0).isoformat(), dt.strftime("%Y-%m-%d"), True
        except ValueError:
            pass

    # 2. NSE RSS format: 11-Dec-2026 08:41:27
    try:
        dt = datetime.strptime(ts, "%d-%b-%Y %H:%M:%S").replace(tzinfo=IST)
        return dt.isoformat(), dt.strftime("%Y-%m-%d"), True
    except ValueError:
        pass

    # 3. SEBI RSS format: 10 Dec, 2026 +0530 (date precision only)
    for fmt in ("%d %b, %Y %z", "%d %b %Y %z"):
        try:
            dt = datetime.strptime(ts, fmt).astimezone(IST)
            return dt.replace(hour=0, minute=0, second=0).isoformat(), dt.strftime("%Y-%m-%d"), False
        except ValueError:
            pass

    # 4. Generic ISO-8601 fallback
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
        else:
            dt = dt.astimezone(IST)
        return dt.replace(microsecond=0).isoformat(), dt.strftime("%Y-%m-%d"), True
    except ValueError:
        return None, None, False


class EventNormalizer:
    """Normalizes heterogeneous raw exchange/regulator records into canonical dicts."""

    def __init__(self, mapper: CompanyMapper | None = None) -> None:
        self.mapper = mapper or CompanyMapper()

    def normalize_bse(self, raw: dict[str, Any]) -> dict[str, Any]:
        company_raw = clean_text(raw.get("SLONGNAME"))
        bse_code = str(raw.get("SCRIP_CD")).strip() if raw.get("SCRIP_CD") is not None else None
        mapped = self.mapper.resolve(company_raw, bse_code=bse_code)

        pub_iso, ev_date, time_verified = normalize_timestamp_ist(
            raw.get("DT_TM") or raw.get("NEWS_DT") or raw.get("DissemDT")
        )

        headline = clean_text(raw.get("HEADLINE")) or clean_text(raw.get("NEWSSUB"))
        newssub = clean_text(raw.get("NEWSSUB"))
        more = clean_text(raw.get("MORE"))
        original_text = " | ".join(p for p in [newssub, headline, more] if p)

        # Strip BSE prefix "Company Ltd - 544419 - " from NEWSSUB for cleaner headline fallback
        if headline == newssub and " - " in headline:
            parts = headline.split(" - ", 2)
            if len(parts) == 3 and parts[1].strip().isdigit():
                headline = parts[2].strip()

        source_url = validate_url(raw.get("_resolved_filing_url")) or validate_url(raw.get("NSURL")) or "https://www.bseindia.com/corporates/ann.html"

        return {
            "raw_key": raw.get("_raw_key"),
            "source_doc_id": raw.get("NEWSID") or raw.get("XML_NAME") or raw.get("ATTACHMENTNAME"),
            "company_name": mapped.company_name,
            "symbol": mapped.symbol,
            "bse_code": mapped.bse_code,
            "isin": mapped.isin,
            "mapping_status": mapped.mapping_status,
            "sector": mapped.sector,
            "sector_verified": mapped.sector_verified,
            "exchange": "BSE",
            "source_name": raw.get("_source_name") or "BSE Corporate Announcements",
            "source_url": source_url,
            "raw_category": clean_text(raw.get("CATEGORYNAME")),
            "raw_subcategory": clean_text(raw.get("SUBCATNAME")),
            "headline": headline or newssub or "Corporate Announcement",
            "original_announcement": original_text or headline,
            "event_date": ev_date,
            "published_at": pub_iso,
            "published_time_verified": time_verified,
            "collected_at": raw.get("_collected_at"),
        }

    def normalize_nse_rss(self, raw: dict[str, Any]) -> dict[str, Any]:
        title_company = clean_text(raw.get("title"))
        desc = clean_text(raw.get("description"))

        symbol_hint = None
        if " : " in desc:
            prefix = desc.split(" : ", 1)[0].strip()
            if prefix.isalnum() and prefix.isupper() and len(prefix) <= 15:
                symbol_hint = prefix

        mapped = self.mapper.resolve(title_company, symbol_hint=symbol_hint)
        pub_iso, ev_date, time_verified = normalize_timestamp_ist(raw.get("pubDate"))
        source_url = validate_url(raw.get("link")) or "https://www.nseindia.com/companies-listing/corporate-filings-announcements"

        # Derive concise headline from RSS description when available
        headline = desc
        marker = " has informed the Exchange "
        if marker in desc:
            after = desc.split(marker, 1)[1].strip()
            headline = after[0].upper() + after[1:] if after else desc
        headline = headline.split("|SUBJECT:")[0].strip()
        if len(headline) > 180:
            headline = headline[:177].rstrip() + "..."

        return {
            "raw_key": raw.get("_raw_key"),
            "source_doc_id": source_url.rsplit("/", 1)[-1] if source_url.endswith(".pdf") else None,
            "company_name": mapped.company_name,
            "symbol": mapped.symbol,
            "bse_code": mapped.bse_code,
            "isin": mapped.isin,
            "mapping_status": mapped.mapping_status,
            "sector": mapped.sector,
            "sector_verified": mapped.sector_verified,
            "exchange": "NSE",
            "source_name": raw.get("_source_name") or "NSE RSS Feeds",
            "source_url": source_url,
            "raw_category": "NSE RSS Disclosure",
            "raw_subcategory": "Online Announcements",
            "headline": headline or title_company,
            "original_announcement": desc or title_company,
            "event_date": ev_date,
            "published_at": pub_iso,
            "published_time_verified": time_verified,
            "collected_at": raw.get("_collected_at"),
        }

    def normalize_sebi(self, raw: dict[str, Any]) -> dict[str, Any]:
        title = clean_text(raw.get("title"))
        desc = clean_text(raw.get("description")) or title

        # Conservative entity extraction only if "in the matter of <Company>" explicitly appears
        entity_hint = None
        m = re.search(r"in the matter of\s+([A-Za-z0-9\s&.,()-]+?)(?:\s*\(|:|$)", title, re.IGNORECASE)
        if m:
            entity_hint = m.group(1).strip(" .:-")

        mapped = self.mapper.resolve(entity_hint)
        pub_iso, ev_date, time_verified = normalize_timestamp_ist(raw.get("pubDate"))
        source_url = validate_url(raw.get("link")) or "https://www.sebi.gov.in/"

        return {
            "raw_key": raw.get("_raw_key"),
            "source_doc_id": None,
            "company_name": mapped.company_name if entity_hint else "SEBI Regulatory Filing (Entity Unmapped)",
            "symbol": mapped.symbol,
            "bse_code": mapped.bse_code,
            "isin": mapped.isin,
            "mapping_status": mapped.mapping_status if entity_hint else "UNMAPPED",
            "sector": mapped.sector,
            "sector_verified": mapped.sector_verified,
            "exchange": "SEBI",
            "source_name": raw.get("_source_name") or "SEBI Corporate Filings",
            "source_url": source_url,
            "raw_category": "SEBI RSS",
            "raw_subcategory": "Regulatory / Enforcement",
            "headline": title,
            "original_announcement": desc,
            "event_date": ev_date,
            "published_at": pub_iso,
            "published_time_verified": time_verified,
            "collected_at": raw.get("_collected_at"),
        }

    def normalize_record(self, raw: dict[str, Any]) -> dict[str, Any]:
        sid = raw.get("_source_id")
        if sid == "bse-announcements":
            return self.normalize_bse(raw)
        if sid == "nse-rss":
            return self.normalize_nse_rss(raw)
        if sid == "sebi-filings":
            return self.normalize_sebi(raw)
        raise ValueError(f"Unsupported source_id for normalization: {sid}")
