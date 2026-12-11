"""Base collector contract, polite HTTP transport, and raw archival storage."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
import hashlib
import json
import logging
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parent.parent.parent
RAW_DIR = ROOT / "data" / "raw"

logger = logging.getLogger("mits_events.collectors")


@dataclass
class SourceHealth:
    source_id: str
    source_name: str
    source_type: str
    official_url: str
    accessibility_status: str
    last_successful_fetch: str | None
    latest_publication_detected: str | None
    records_collected: int
    error_status: str
    last_error_message: str | None
    phase2_verification_notes: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_polite_session(extra_headers: dict[str, str] | None = None) -> requests.Session:
    """Create a requests.Session with conservative retries and polite User-Agent."""
    session = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=0.8,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET", "HEAD"]),
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-IN,en;q=0.9",
        }
    )
    if extra_headers:
        session.headers.update(extra_headers)
    return session


class BaseCollector(ABC):
    """Abstract base for all MITS-EVENTS Phase 2 collectors."""

    source_id: str = ""
    source_name: str = ""
    source_type: str = ""
    official_url: str = ""
    raw_subdir: str = ""
    verification_notes: str = ""
    request_delay_sec: float = 0.75

    def __init__(self, raw_root: Path | None = None) -> None:
        self.raw_root = raw_root or RAW_DIR
        self.source_raw_dir = self.raw_root / self.raw_subdir
        self.source_raw_dir.mkdir(parents=True, exist_ok=True)
        self.seen_index_path = self.source_raw_dir / "seen_keys.json"

    def _load_seen_keys(self) -> set[str]:
        if not self.seen_index_path.exists():
            return set()
        try:
            data = json.loads(self.seen_index_path.read_text(encoding="utf-8"))
            return set(data.get("keys", []))
        except Exception:
            return set()

    def _save_seen_keys(self, keys: set[str]) -> None:
        payload = {
            "updated_at": datetime.now(IST).isoformat(timespec="seconds"),
            "count": len(keys),
            "keys": sorted(keys),
        }
        self.seen_index_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    def archive_raw_payload(self, run_date: str, records: list[dict[str, Any]], raw_meta: dict[str, Any]) -> Path:
        """Persist raw source records unmodified before any normalization."""
        day_dir = self.source_raw_dir / run_date
        day_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(IST).strftime("%H%M%S")
        out_path = day_dir / f"raw_{stamp}.json"
        envelope = {
            "source_id": self.source_id,
            "source_name": self.source_name,
            "collected_at": datetime.now(IST).isoformat(timespec="seconds"),
            "meta": raw_meta,
            "record_count": len(records),
            "records": records,
        }
        out_path.write_text(json.dumps(envelope, indent=2, ensure_ascii=False), encoding="utf-8")
        return out_path

    def load_all_raw_records(self, target_date: str | None = None) -> list[dict[str, Any]]:
        """Load archived raw records for deterministic idempotent reprocessing."""
        records: list[dict[str, Any]] = []
        if not self.source_raw_dir.exists():
            return records
        search_dirs = (
            [self.source_raw_dir / target_date]
            if target_date and (self.source_raw_dir / target_date).exists()
            else sorted(p for p in self.source_raw_dir.iterdir() if p.is_dir())
        )
        for day_dir in search_dirs:
            for file_path in sorted(day_dir.glob("raw_*.json")):
                try:
                    data = json.loads(file_path.read_text(encoding="utf-8"))
                    records.extend(data.get("records", []))
                except Exception as exc:
                    logger.warning("Failed reading raw file %s: %s", file_path, exc)
        return records

    @staticmethod
    def compute_raw_key(*parts: Any) -> str:
        joined = "|".join("" if p is None else str(p).strip() for p in parts)
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:24]

    def polite_sleep(self) -> None:
        time.sleep(self.request_delay_sec)

    @abstractmethod
    def collect(self, target_date: str | None = None, max_pages: int = 3) -> tuple[list[dict[str, Any]], SourceHealth]:
        """Collect new raw records and return (new_records, SourceHealth)."""
