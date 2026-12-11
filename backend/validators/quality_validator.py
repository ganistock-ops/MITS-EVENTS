"""Data Validation & Quality Control Gate (logs rejected/incomplete records)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
import json
import re


IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parent.parent.parent
CATEGORIES_PATH = ROOT / "config" / "event_categories.json"
RULES_PATH = ROOT / "config" / "classification_rules.json"

ISO_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\+\d{2}:\d{2}|Z)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class QualityValidator:
    """Validates analyzed event records before JSON publishing."""

    def __init__(self) -> None:
        cat_cfg = json.loads(CATEGORIES_PATH.read_text(encoding="utf-8"))
        rules_cfg = json.loads(RULES_PATH.read_text(encoding="utf-8"))
        self.valid_categories = {c["name"] for c in cat_cfg["categories"]}
        self.valid_sectors = set(cat_cfg["sectors"])
        self.valid_priorities = {b["label"] for b in rules_cfg["priority_bands"]}
        self.valid_impacts = set(rules_cfg["impact_classifications"])

    @staticmethod
    def _valid_url(url: str | None) -> bool:
        if not url:
            return False
        try:
            p = urlparse(url)
            return p.scheme in ("http", "https") and bool(p.netloc)
        except Exception:
            return False

    def validate_batch(
        self,
        records: list[dict[str, Any]],
        review_log_path: Path | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        accepted: list[dict[str, Any]] = []
        rejected: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        required_fields = (
            "event_id",
            "company_name",
            "exchange",
            "sector",
            "headline",
            "original_announcement",
            "event_category",
            "priority",
            "impact_classification",
            "event_date",
            "published_at",
            "source_name",
            "source_url",
        )

        for rec in records:
            reasons: list[str] = []

            for field in required_fields:
                if rec.get(field) in (None, ""):
                    reasons.append(f"Missing required field: {field}")

            if rec.get("is_demo") is True:
                reasons.append("Demo record must never enter production output")

            eid = rec.get("event_id")
            if eid in seen_ids:
                reasons.append(f"Duplicate event_id: {eid}")

            if not self._valid_url(rec.get("source_url")):
                reasons.append(f"Invalid source_url: {rec.get('source_url')}")

            if not DATE_RE.match(str(rec.get("event_date") or "")):
                reasons.append(f"Invalid event_date: {rec.get('event_date')}")

            if not ISO_TS_RE.match(str(rec.get("published_at") or "")):
                reasons.append(f"Invalid published_at ISO timestamp: {rec.get('published_at')}")

            if rec.get("event_category") not in self.valid_categories:
                reasons.append(f"Unsupported event_category: {rec.get('event_category')}")

            if rec.get("sector") not in self.valid_sectors:
                reasons.append(f"Unsupported sector: {rec.get('sector')}")

            if rec.get("priority") not in self.valid_priorities:
                reasons.append(f"Unsupported priority: {rec.get('priority')}")

            if rec.get("impact_classification") not in self.valid_impacts:
                reasons.append(f"Unsupported impact_classification: {rec.get('impact_classification')}")

            score = rec.get("priority_score")
            if not isinstance(score, (int, float)) or not (0 <= score <= 100):
                reasons.append(f"Invalid priority_score: {score}")

            if reasons:
                rejected.append({"event_id": eid, "company_name": rec.get("company_name"), "reasons": reasons, "record": rec})
            else:
                seen_ids.add(eid)
                accepted.append(rec)

        if review_log_path is not None:
            review_log_path.parent.mkdir(parents=True, exist_ok=True)
            log_payload = {
                "validated_at": datetime.now(IST).isoformat(timespec="seconds"),
                "accepted_count": len(accepted),
                "rejected_count": len(rejected),
                "rejected_records": rejected,
            }
            review_log_path.write_text(
                json.dumps(log_payload, indent=2, ensure_ascii=False), encoding="utf-8"
            )

        return accepted, rejected
