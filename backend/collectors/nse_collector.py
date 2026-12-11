"""NSE RSS Feeds collector (VERIFIED ACCESS via nsearchives.nseindia.com RSS & EQUITY_L.csv)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from .source_base import BaseCollector, IST, SourceHealth, build_polite_session, logger


class NSECollector(BaseCollector):
    source_id = "nse-rss"
    source_name = "NSE RSS Feeds"
    source_type = "Official Exchange RSS Feed"
    official_url = "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml"
    raw_subdir = "nse"
    verification_notes = (
        "VERIFIED ACCESS: Official nsearchives.nseindia.com RSS 2.0 feed. "
        "Note: www.nseindia.com/api/corporate-announcements is ACCESS RESTRICTED and intentionally not queried."
    )

    EQUITY_MASTER_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"

    def refresh_equity_master(self, force: bool = False) -> Path | None:
        """Download official NSE EQUITY_L.csv master for zero-guessing symbol/ISIN mapping."""
        master_path = self.source_raw_dir / "equity_master.csv"
        if master_path.exists() and not force:
            age_hours = (datetime.now().timestamp() - master_path.stat().st_mtime) / 3600.0
            if age_hours < 24:
                return master_path
        try:
            session = build_polite_session({"Accept": "text/csv, */*"})
            resp = session.get(self.EQUITY_MASTER_URL, timeout=20)
            resp.raise_for_status()
            if "SYMBOL,NAME OF COMPANY" in resp.text[:200]:
                master_path.write_text(resp.text, encoding="utf-8")
                return master_path
        except Exception as exc:
            logger.warning("Could not refresh NSE EQUITY_L.csv: %s", exc)
        return master_path if master_path.exists() else None

    def collect(
        self,
        target_date: str | None = None,
        max_pages: int = 1,
        include_mf_nav: bool = False,
    ) -> tuple[list[dict[str, Any]], SourceHealth]:
        now_ist = datetime.now(IST)
        date_iso = target_date or now_ist.strftime("%Y-%m-%d")

        session = build_polite_session({"Accept": "application/xml, text/xml, */*"})
        seen_keys = self._load_seen_keys()
        new_records: list[dict[str, Any]] = []
        latest_pub: str | None = None
        skipped_nav = 0

        try:
            self.refresh_equity_master(force=False)
            resp = session.get(self.official_url, timeout=20)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            items = root.findall(".//item")

            for item in items:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                description = (item.findtext("description") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()

                if pub_date and (latest_pub is None):
                    latest_pub = pub_date

                if not include_mf_nav and "net asset value (per unit)" in description.lower():
                    skipped_nav += 1
                    continue

                raw_key = self.compute_raw_key("NSE_RSS", title, pub_date, link or description[:120])
                if raw_key in seen_keys:
                    continue

                record = {
                    "title": title,
                    "link": link or "https://www.nseindia.com/companies-listing/corporate-filings-announcements",
                    "description": description,
                    "pubDate": pub_date,
                    "_raw_key": raw_key,
                    "_collected_at": datetime.now(IST).isoformat(timespec="seconds"),
                    "_source_id": self.source_id,
                    "_source_name": self.source_name,
                    "_exchange": "NSE",
                }
                new_records.append(record)
                seen_keys.add(raw_key)

            if new_records:
                self.archive_raw_payload(
                    date_iso,
                    new_records,
                    {"total_rss_items": len(items), "filtered_mf_nav_items": skipped_nav},
                )
                self._save_seen_keys(seen_keys)

            return new_records, SourceHealth(
                source_id=self.source_id,
                source_name=self.source_name,
                source_type=self.source_type,
                official_url=self.official_url,
                accessibility_status="CONNECTED",
                last_successful_fetch=datetime.now(IST).isoformat(timespec="seconds"),
                latest_publication_detected=latest_pub,
                records_collected=len(new_records),
                error_status="NONE",
                last_error_message=None,
                phase2_verification_notes=self.verification_notes,
            )
        except Exception as exc:
            logger.exception("NSE RSS collection failed: %s", exc)
            return [], SourceHealth(
                source_id=self.source_id,
                source_name=self.source_name,
                source_type=self.source_type,
                official_url=self.official_url,
                accessibility_status="TEMPORARILY UNAVAILABLE",
                last_successful_fetch=None,
                latest_publication_detected=None,
                records_collected=0,
                error_status="ERROR",
                last_error_message=str(exc),
                phase2_verification_notes=self.verification_notes,
            )
