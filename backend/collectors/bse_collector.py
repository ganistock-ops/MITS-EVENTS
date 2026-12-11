"""BSE Corporate Announcements collector (VERIFIED ACCESS via public JSON API)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .source_base import BaseCollector, IST, SourceHealth, build_polite_session, logger


class BSECollector(BaseCollector):
    source_id = "bse-announcements"
    source_name = "BSE Corporate Announcements"
    source_type = "Official Exchange Filing Portal"
    official_url = "https://www.bseindia.com/corporates/ann.html"
    raw_subdir = "bse"
    verification_notes = (
        "VERIFIED ACCESS: Official api.bseindia.com JSON endpoint with Referer header and polite throttling."
    )

    API_URL = "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
    ATTACH_LIVE_PREFIX = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/"

    def collect(
        self,
        target_date: str | None = None,
        max_pages: int = 3,
    ) -> tuple[list[dict[str, Any]], SourceHealth]:
        now_ist = datetime.now(IST)
        date_iso = target_date or now_ist.strftime("%Y-%m-%d")
        bse_date = date_iso.replace("-", "")

        session = build_polite_session(
            {
                "Accept": "application/json, text/plain, */*",
                "Referer": "https://www.bseindia.com/",
                "Origin": "https://www.bseindia.com",
            }
        )

        seen_keys = self._load_seen_keys()
        new_records: list[dict[str, Any]] = []
        all_fetched_count = 0
        latest_dt: str | None = None

        try:
            for page in range(1, max_pages + 1):
                params = {
                    "pageno": str(page),
                    "strCat": "-1",
                    "strPrevDate": bse_date,
                    "strScrip": "",
                    "strSearch": "P",
                    "strToDate": bse_date,
                    "strType": "C",
                    "subcategory": "-1",
                }
                resp = session.get(self.API_URL, params=params, timeout=15)
                if resp.status_code == 403:
                    return [], SourceHealth(
                        source_id=self.source_id,
                        source_name=self.source_name,
                        source_type=self.source_type,
                        official_url=self.official_url,
                        accessibility_status="ACCESS RESTRICTED",
                        last_successful_fetch=None,
                        latest_publication_detected=None,
                        records_collected=0,
                        error_status="ERROR",
                        last_error_message="HTTP 403 returned by BSE API.",
                        phase2_verification_notes=self.verification_notes,
                    )
                resp.raise_for_status()
                payload = resp.json()
                rows = payload.get("Table") or []
                if not rows:
                    break

                all_fetched_count += len(rows)
                for row in rows:
                    dt_raw = row.get("DT_TM") or row.get("NEWS_DT")
                    if dt_raw and (latest_dt is None or dt_raw > latest_dt):
                        latest_dt = dt_raw

                    raw_key = self.compute_raw_key(
                        "BSE",
                        row.get("NEWSID") or row.get("XML_NAME"),
                        row.get("SCRIP_CD"),
                        dt_raw,
                    )
                    if raw_key in seen_keys:
                        continue

                    attachment = (row.get("ATTACHMENTNAME") or "").strip()
                    filing_url = (
                        f"{self.ATTACH_LIVE_PREFIX}{attachment}"
                        if attachment
                        else (row.get("NSURL") or self.official_url)
                    )

                    enriched = dict(row)
                    enriched["_raw_key"] = raw_key
                    enriched["_collected_at"] = datetime.now(IST).isoformat(timespec="seconds")
                    enriched["_source_id"] = self.source_id
                    enriched["_source_name"] = self.source_name
                    enriched["_exchange"] = "BSE"
                    enriched["_resolved_filing_url"] = filing_url
                    new_records.append(enriched)
                    seen_keys.add(raw_key)

                total_pages = int(rows[0].get("TotalPageCnt") or 1)
                if page >= total_pages:
                    break
                self.polite_sleep()

            if new_records:
                self.archive_raw_payload(
                    date_iso,
                    new_records,
                    {"query_date": date_iso, "fetched_rows": all_fetched_count},
                )
                self._save_seen_keys(seen_keys)

            return new_records, SourceHealth(
                source_id=self.source_id,
                source_name=self.source_name,
                source_type=self.source_type,
                official_url=self.official_url,
                accessibility_status="CONNECTED",
                last_successful_fetch=datetime.now(IST).isoformat(timespec="seconds"),
                latest_publication_detected=latest_dt,
                records_collected=len(new_records),
                error_status="NONE",
                last_error_message=None,
                phase2_verification_notes=self.verification_notes,
            )
        except Exception as exc:
            logger.exception("BSE collection failed: %s", exc)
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
