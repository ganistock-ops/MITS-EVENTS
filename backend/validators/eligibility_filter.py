"""Production Eligibility Filter — separates verified listed-company filings from review queue."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
import json
import re


IST = ZoneInfo("Asia/Kolkata")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# SEBI enforcement/appeal topics that typically target individuals/unlisted intermediaries
SEBI_INDIVIDUAL_PATTERNS = (
    r"\bappeal\s+no\.?\b",
    r"\bdefaulter\b",
    r"\brecovery\s+certificate\b",
    r"\brelease\s+order\b",
    r"\bnotice\s+of\s+demand\b",
    r"\bpan:\s*[a-z]{5}\d{4}[a-z]\b",
    r"\bresearch\s+analyst\b",
    r"\binvestment\s+adviser\b",
    r"\bproprietor\b",
)


class ProductionEligibilityFilter:
    """Separates publication-eligible listed-company events from review_queue.json."""

    def filter_events(
        self,
        validated_events: list[dict[str, Any]],
        review_queue_path: Path | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        eligible: list[dict[str, Any]] = []
        review_queue: list[dict[str, Any]] = []

        for ev in validated_events:
            reason = self._check_exclusion_reason(ev)
            if reason:
                review_entry = dict(ev)
                review_entry["exclusion_reason"] = reason
                review_entry["review_status"] = "HELD_FOR_REVIEW"
                review_queue.append(review_entry)
            else:
                eligible.append(ev)

        if review_queue_path is not None:
            review_queue_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "generated_at": datetime.now(IST).isoformat(timespec="seconds"),
                "eligible_count": len(eligible),
                "review_queue_count": len(review_queue),
                "records": review_queue,
            }
            tmp_path = review_queue_path.with_suffix(".json.tmp")
            tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp_path.replace(review_queue_path)

        return eligible, review_queue

    @staticmethod
    def _check_exclusion_reason(ev: dict[str, Any]) -> str | None:
        if ev.get("is_demo") is True:
            return "Demo record excluded from live production feed."

        mapping_status = ev.get("mapping_status") or "UNMAPPED"
        symbol = ev.get("symbol")
        bse_code = ev.get("bse_code")
        company_name = (ev.get("company_name") or "").strip()
        source_url = (ev.get("source_url") or "").strip()
        event_date = str(ev.get("event_date") or "")

        if not source_url.startswith(("https://", "http://")):
            return "Missing or invalid traceable official source URL."

        if not DATE_RE.match(event_date):
            return "Missing or invalid event_date."

        if mapping_status == "UNMAPPED" or company_name.lower() in ("", "unmapped entity", "sebi regulatory filing (entity unmapped)"):
            return "Unmapped entity without verified NSE symbol or BSE scrip code."

        if mapping_status == "VERIFIED_NSE_MASTER" and not symbol:
            return "NSE master status missing verified trading symbol."

        if mapping_status == "BSE_SCRIP_ONLY" and (not bse_code or not str(bse_code).isdigit()):
            return "BSE-only record missing valid numeric BSE scrip code."

        if ev.get("exchange") == "SEBI":
            combined = f"{ev.get('headline', '')} {ev.get('original_announcement', '')}".lower()
            if not symbol and not bse_code:
                return "SEBI filing without verified listed-company identifier."
            if any(re.search(pat, combined, re.IGNORECASE) for pat in SEBI_INDIVIDUAL_PATTERNS) and mapping_status != "VERIFIED_NSE_MASTER":
                return "SEBI enforcement/appeal matter not verified against a listed issuer."

        return None
