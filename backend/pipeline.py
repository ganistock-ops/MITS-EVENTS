"""End-to-End MITS-EVENTS Pipeline Runner (Phase 2/3 Production-Grade)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.analyzers.rule_engine import RuleBasedAnalyzer
from backend.classifiers.event_classifier import EventClassifier
from backend.collectors.bse_collector import BSECollector
from backend.collectors.mca_collector import MCACollector
from backend.collectors.nse_collector import NSECollector
from backend.collectors.sebi_collector import SEBICollector
from backend.normalizers.company_mapper import CompanyMapper
from backend.normalizers.deduplicator import deduplicate_events
from backend.normalizers.event_normalizer import EventNormalizer
from backend.publishers.json_publisher import JsonPublisher, safe_read_json
from backend.validators.eligibility_filter import ProductionEligibilityFilter
from backend.validators.quality_validator import QualityValidator


IST = ZoneInfo("Asia/Kolkata")


def _load_previous_sources() -> dict[str, dict[str, Any]]:
    prev = safe_read_json(ROOT / "metadata" / "sources.json") or safe_read_json(
        ROOT / "data" / "published" / "metadata" / "sources.json"
    )
    if not prev:
        return {}
    return {s.get("source_id"): s for s in (prev.get("sources") or []) if s.get("source_id")}


def _enrich_source_health(
    health_dict: dict[str, Any],
    prev_map: dict[str, dict[str, Any]],
    retrieved_count: int,
    accepted_count: int,
    rejected_count: int,
    run_ts: str,
) -> dict[str, Any]:
    sid = health_dict["source_id"]
    prev = prev_map.get(sid, {})
    status = health_dict.get("accessibility_status")

    if status == "CONNECTED":
        run_status = "SUCCESS"
    elif status == "ACCESS RESTRICTED":
        run_status = "RESTRICTED"
    elif status == "NOT CHECKED":
        run_status = "NOT_CHECKED"
    else:
        run_status = "FAILED"
        # Preserve previous successful fetch timestamp when current run fails
        if not health_dict.get("last_successful_fetch") and prev.get("last_successful_fetch"):
            health_dict["last_successful_fetch"] = prev["last_successful_fetch"]
        if not health_dict.get("latest_publication_detected") and prev.get("latest_publication_detected"):
            health_dict["latest_publication_detected"] = prev["latest_publication_detected"]

    health_dict["current_run_status"] = run_status
    health_dict["records_collected"] = retrieved_count
    health_dict["records_retrieved"] = retrieved_count
    health_dict["records_accepted"] = accepted_count
    health_dict["records_rejected"] = rejected_count
    health_dict["last_run_timestamp"] = run_ts
    return health_dict


def run_pipeline(
    target_date: str | None = None,
    max_bse_pages: int = 5,
    allow_empty: bool = False,
) -> dict[str, Any]:
    run_ts = datetime.now(IST).isoformat(timespec="seconds")
    date_iso = target_date or datetime.now(IST).strftime("%Y-%m-%d")

    bse = BSECollector()
    nse = NSECollector()
    sebi = SEBICollector()
    mca = MCACollector()

    # 1. Collect from verified sources (fault-isolated per source)
    bse_new, bse_health = bse.collect(target_date=date_iso, max_pages=max_bse_pages)
    nse_new, nse_health = nse.collect(target_date=date_iso)
    sebi_new, sebi_health = sebi.collect(target_date=date_iso)
    _, mca_health = mca.collect(target_date=date_iso)

    # Check primary source availability (BSE & NSE RSS)
    primary_connected = any(
        h.accessibility_status == "CONNECTED" for h in (bse_health, nse_health)
    )
    if not primary_connected:
        raise RuntimeError(
            "All primary exchange sources (BSE & NSE RSS) failed during this run. "
            "Aborting publish to protect existing data."
        )

    nse_api_restricted = {
        "source_id": "nse-announcements",
        "source_name": "NSE Corporate Announcements",
        "source_type": "Official Exchange Filing Portal",
        "official_url": "https://www.nseindia.com/companies-listing/corporate-filings-announcements",
        "accessibility_status": "ACCESS RESTRICTED",
        "last_successful_fetch": None,
        "latest_publication_detected": None,
        "records_collected": 0,
        "error_status": "WARNING",
        "last_error_message": "Stateless JSON API timed out during audit (edge session gating). Covered via NSE RSS Feeds.",
        "phase2_verification_notes": "Intentionally bypassed; using verified nsearchives.nseindia.com RSS feed instead.",
    }
    company_disclosures = {
        "source_id": "company-disclosures",
        "source_name": "Other Verified Public Company Disclosures",
        "source_type": "Issuer Investor-Relations Filings",
        "official_url": "https://www.nseindia.com/companies-listing/corporate-filings-announcements",
        "accessibility_status": "NOT CHECKED",
        "last_successful_fetch": None,
        "latest_publication_detected": None,
        "records_collected": 0,
        "error_status": "NONE",
        "last_error_message": None,
        "phase2_verification_notes": "Optional cross-check source; deferred.",
    }

    # 2. Load ALL archived raw records for target_date (idempotent across repeat runs)
    raw_bse = bse.load_all_raw_records(target_date=date_iso)
    raw_nse = nse.load_all_raw_records(target_date=date_iso)
    raw_sebi = sebi.load_all_raw_records(target_date=date_iso)
    all_raw = raw_bse + raw_nse + raw_sebi

    # 3. Normalize + Company Map
    mapper = CompanyMapper()
    normalizer = EventNormalizer(mapper=mapper)
    normalized: list[dict[str, Any]] = []
    norm_errors: list[dict[str, Any]] = []

    for raw in all_raw:
        try:
            normalized.append(normalizer.normalize_record(raw))
        except Exception as exc:
            norm_errors.append({"raw_key": raw.get("_raw_key"), "error": str(exc)})

    # 4. Deduplicate across exchanges & runs
    deduped, duplicates_merged = deduplicate_events(normalized)

    # 5. Classify + Rule-based Analysis
    classifier = EventClassifier()
    analyzer = RuleBasedAnalyzer()
    analyzed: list[dict[str, Any]] = []
    for ev in deduped:
        cls_res = classifier.classify(ev)
        ev["event_category"] = cls_res.event_category
        ev["classification_confidence"] = cls_res.confidence
        ev["needs_review"] = cls_res.needs_review
        ev["matched_rule"] = cls_res.matched_rule
        analyzed.append(analyzer.analyze(ev))

    # 6. Schema & Quality Validation Gate
    validator = QualityValidator()
    review_log = ROOT / "data" / "processed" / "rejected_review_log.json"
    schema_accepted, schema_rejected = validator.validate_batch(analyzed, review_log_path=review_log)

    # 7. Production Eligibility Filter (listed entities only -> main feed; others -> review_queue.json)
    eligibility = ProductionEligibilityFilter()
    review_queue_path = ROOT / "data" / "processed" / "review_queue.json"
    eligible_events, held_for_review = eligibility.filter_events(
        schema_accepted, review_queue_path=review_queue_path
    )

    # Compute per-source accepted / rejected counts
    def _count_for_exchange(events_list: list[dict[str, Any]], token: str) -> int:
        return sum(1 for e in events_list if token in (e.get("exchange") or ""))

    prev_sources = _load_previous_sources()
    source_health_list = [
        _enrich_source_health(nse_api_restricted, prev_sources, 0, 0, 0, run_ts),
        _enrich_source_health(
            nse_health.to_dict(),
            prev_sources,
            len(raw_nse),
            _count_for_exchange(eligible_events, "NSE"),
            _count_for_exchange(held_for_review, "NSE"),
            run_ts,
        ),
        _enrich_source_health(
            bse_health.to_dict(),
            prev_sources,
            len(raw_bse),
            _count_for_exchange(eligible_events, "BSE"),
            _count_for_exchange(held_for_review, "BSE"),
            run_ts,
        ),
        _enrich_source_health(
            sebi_health.to_dict(),
            prev_sources,
            len(raw_sebi),
            _count_for_exchange(eligible_events, "SEBI"),
            _count_for_exchange(held_for_review, "SEBI"),
            run_ts,
        ),
        _enrich_source_health(mca_health.to_dict(), prev_sources, 0, 0, 0, run_ts),
        _enrich_source_health(company_disclosures, prev_sources, 0, 0, 0, run_ts),
    ]

    stats = {
        "run_at": run_ts,
        "target_date": date_iso,
        "newly_collected_this_run": {
            "bse": len(bse_new),
            "nse_rss": len(nse_new),
            "sebi": len(sebi_new),
        },
        "total_raw_records_loaded": len(all_raw),
        "normalized_count": len(normalized),
        "normalization_errors": len(norm_errors),
        "duplicates_merged": duplicates_merged,
        "unique_events_after_dedup": len(deduped),
        "schema_accepted": len(schema_accepted),
        "schema_rejected": len(schema_rejected),
        "eligible_published_count": len(eligible_events),
        "review_queue_count": len(held_for_review),
        "company_mapping_breakdown": {
            "verified_nse_master": sum(
                1 for e in eligible_events if e.get("mapping_status") == "VERIFIED_NSE_MASTER"
            ),
            "bse_scrip_only": sum(
                1 for e in eligible_events if e.get("mapping_status") == "BSE_SCRIP_ONLY"
            ),
            "held_unmapped_in_review_queue": len(held_for_review),
        },
    }

    # 8. Publish atomically to data/published/ and public repo root
    publisher = JsonPublisher()
    published_info = publisher.publish(
        eligible_events,
        source_health_list,
        stats,
        allow_empty_events=allow_empty,
    )

    report = {
        "stats": stats,
        "sources": source_health_list,
        "published_paths": published_info,
    }
    report_path = ROOT / "data" / "processed" / "last_run_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run MITS-EVENTS production pipeline")
    parser.add_argument("--date", default=None, help="Target IST date YYYY-MM-DD (default: today)")
    parser.add_argument("--max-bse-pages", type=int, default=5, help="Max BSE pages to fetch")
    parser.add_argument("--allow-empty", action="store_true", help="Allow publishing empty run")
    args = parser.parse_args()
    out = run_pipeline(
        target_date=args.date,
        max_bse_pages=args.max_bse_pages,
        allow_empty=args.allow_empty,
    )
    print(json.dumps(out["stats"], indent=2, ensure_ascii=False))
