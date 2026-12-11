"""SEBI Corporate Filings RSS collector (VERIFIED ACCESS via www.sebi.gov.in/sebirss.xml)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
import xml.etree.ElementTree as ET

from .source_base import BaseCollector, IST, SourceHealth, build_polite_session, logger


class SEBICollector(BaseCollector):
    source_id = "sebi-filings"
    source_name = "SEBI Corporate Filings"
    source_type = "Regulator Disclosure Portal"
    official_url = "https://www.sebi.gov.in/sebirss.xml"
    raw_subdir = "sebi"
    verification_notes = (
        "VERIFIED ACCESS: Official SEBI RSS 2.0 feed (robots.txt Allow: /). "
        "Sanitizes occasional duplicated https://www.sebi.gov.in/ prefix in RSS <link>."
    )

    @staticmethod
    def _clean_sebi_link(raw_link: str) -> str:
        link = (raw_link or "").strip()
        dup_prefix = "https://www.sebi.gov.in/https://"
        if link.startswith(dup_prefix):
            return "https://" + link[len(dup_prefix) :]
        return link or "https://www.sebi.gov.in/"

    def collect(
        self,
        target_date: str | None = None,
        max_pages: int = 1,
    ) -> tuple[list[dict[str, Any]], SourceHealth]:
        now_ist = datetime.now(IST)
        date_iso = target_date or now_ist.strftime("%Y-%m-%d")

        session = build_polite_session({"Accept": "text/xml, application/xml, */*"})
        seen_keys = self._load_seen_keys()
        new_records: list[dict[str, Any]] = []
        latest_pub: str | None = None

        try:
            resp = session.get(self.official_url, timeout=20)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            items = root.findall(".//item")

            for item in items:
                title = (item.findtext("title") or "").strip()
                description = (item.findtext("description") or "").strip()
                link = self._clean_sebi_link(item.findtext("link") or "")
                pub_date = (item.findtext("pubDate") or "").strip()

                if pub_date and latest_pub is None:
                    latest_pub = pub_date

                raw_key = self.compute_raw_key("SEBI", title, pub_date, link)
                if raw_key in seen_keys:
                    continue

                record = {
                    "title": title,
                    "description": description or title,
                    "link": link,
                    "pubDate": pub_date,
                    "_raw_key": raw_key,
                    "_collected_at": datetime.now(IST).isoformat(timespec="seconds"),
                    "_source_id": self.source_id,
                    "_source_name": self.source_name,
                    "_exchange": "SEBI",
                }
                new_records.append(record)
                seen_keys.add(raw_key)

            if new_records:
                self.archive_raw_payload(
                    date_iso,
                    new_records,
                    {"total_rss_items": len(items)},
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
            logger.exception("SEBI RSS collection failed: %s", exc)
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
