"""Atomic Static JSON Publisher for MITS-EVENTS (local + public GitHub repo root)."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
import json
import os

from backend.validators.eligibility_filter import ProductionEligibilityFilter


IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parent.parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
PUBLISHED_DIR = ROOT / "data" / "published"

LIVE_NOTICE = (
    "LIVE PRODUCTION DATASET — Collected from verified official exchange/regulator feeds. "
    "Rule-based classifications are informational only and NOT investment advice."
)


def atomic_write_json(target_path: Path, payload: Any) -> None:
    """Write JSON atomically via temp file + os.replace to prevent partial/corrupted files."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f".{target_path.name}.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp_path, target_path)


def safe_read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


class JsonPublisher:
    """Publishes validated eligible events atomically while preserving historical daily files."""

    def __init__(
        self,
        processed_dir: Path | None = None,
        published_dir: Path | None = None,
        public_root_dir: Path | None = None,
    ) -> None:
        self.processed_dir = processed_dir or PROCESSED_DIR
        self.published_dir = published_dir or PUBLISHED_DIR
        self.public_root_dir = public_root_dir or ROOT

    @staticmethod
    def _merge_historical_events(
        existing_events: list[dict[str, Any]],
        new_events: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Merge eligible events by event_id so historical records are preserved without leaking unmapped items."""
        merged_by_id: dict[str, dict[str, Any]] = {}
        for ev in existing_events:
            eid = ev.get("event_id")
            if eid and not ev.get("is_demo") and ProductionEligibilityFilter._check_exclusion_reason(ev) is None:
                merged_by_id[eid] = ev
        for ev in new_events:
            eid = ev.get("event_id")
            if eid and not ev.get("is_demo") and ProductionEligibilityFilter._check_exclusion_reason(ev) is None:
                merged_by_id[eid] = ev
        return sorted(
            merged_by_id.values(),
            key=lambda e: (e.get("published_at") or "", e.get("priority_score") or 0),
            reverse=True,
        )

    @staticmethod
    def _build_daily_summary_entry(events: list[dict[str, Any]]) -> dict[str, Any]:
        sec_counts: dict[str, int] = defaultdict(int)
        pri_counts: dict[str, int] = defaultdict(int)
        imp_counts: dict[str, int] = defaultdict(int)
        for ev in events:
            sec_counts[ev["sector"]] += 1
            pri_counts[ev["priority"]] += 1
            imp_counts[ev["impact_classification"]] += 1

        top_sorted = sorted(
            events,
            key=lambda e: (e.get("priority_score") or 0, e.get("published_at") or ""),
            reverse=True,
        )
        return {
            "total_events": len(events),
            "high_attention": pri_counts.get("HIGH ATTENTION", 0),
            "important": pri_counts.get("IMPORTANT", 0),
            "positive_candidates": imp_counts.get("POSITIVE CANDIDATE", 0),
            "negative_risks": imp_counts.get("NEGATIVE RISK", 0),
            "dilution_checks": imp_counts.get("DILUTION CHECK", 0),
            "governance_alerts": imp_counts.get("GOVERNANCE ALERT", 0),
            "shareholder_events": imp_counts.get("SHAREHOLDER EVENT", 0),
            "by_priority": dict(pri_counts),
            "by_impact": dict(imp_counts),
            "by_sector": dict(sec_counts),
            "top_important_event_ids": [e["event_id"] for e in top_sorted[:10]],
        }

    def publish(
        self,
        eligible_events: list[dict[str, Any]],
        source_health_list: list[dict[str, Any]],
        pipeline_stats: dict[str, Any],
        allow_empty_events: bool = False,
    ) -> dict[str, Any]:
        now_ist = datetime.now(IST).isoformat(timespec="seconds")

        # Empty-data protection: if 0 eligible events and existing latest.json has valid data, refuse to wipe latest.json
        existing_latest = safe_read_json(self.public_root_dir / "events" / "latest.json") or safe_read_json(
            self.published_dir / "events" / "latest.json"
        )
        if not eligible_events and not allow_empty_events:
            if existing_latest and existing_latest.get("events"):
                raise RuntimeError(
                    "Empty-data protection triggered: 0 eligible events produced while existing published data exists. "
                    "Preserving previously published events/latest.json and manifest.json."
                )

        # Always write private processed trace
        processed_path = self.processed_dir / "events_processed.json"
        atomic_write_json(
            processed_path,
            {
                "generated_at": now_ist,
                "pipeline_stats": pipeline_stats,
                "events": eligible_events,
            },
        )

        # Group incoming eligible events by date and preserve existing daily history
        by_date_new: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for ev in eligible_events:
            by_date_new[ev["event_date"]].append(ev)

        targets = [self.published_dir, self.public_root_dir]
        # Discover all existing historical dates from public root + published dir
        all_dates_set = set(by_date_new.keys())
        for base_dir in targets:
            ev_dir = base_dir / "events"
            if ev_dir.exists():
                for p in ev_dir.glob("????-??-??.json"):
                    all_dates_set.add(p.stem)

        all_merged_by_date: dict[str, list[dict[str, Any]]] = {}
        for d_str in sorted(all_dates_set, reverse=True):
            existing_day = safe_read_json(self.public_root_dir / "events" / f"{d_str}.json") or safe_read_json(
                self.published_dir / "events" / f"{d_str}.json"
            )
            existing_day_events = (existing_day or {}).get("events") or []
            incoming_day_events = by_date_new.get(d_str, [])
            merged_day = self._merge_historical_events(existing_day_events, incoming_day_events)
            if merged_day:
                all_merged_by_date[d_str] = merged_day

        # Rolling latest window: up to last 14 available dates (or up to 200 recent events)
        sorted_dates = sorted(all_merged_by_date.keys(), reverse=True)
        latest_events: list[dict[str, Any]] = []
        for d_str in sorted_dates[:14]:
            latest_events.extend(all_merged_by_date[d_str])
        latest_events = sorted(
            latest_events,
            key=lambda e: (e.get("published_at") or "", e.get("priority_score") or 0),
            reverse=True,
        )[:250]

        active_ref_date = sorted_dates[0] if sorted_dates else datetime.now(IST).strftime("%Y-%m-%d")

        latest_payload = {
            "schema_version": "1.0.0",
            "dataset_mode": "LIVE",
            "notice": LIVE_NOTICE,
            "generated_at": now_ist,
            "last_data_refresh_at": now_ist,
            "active_reference_date": active_ref_date,
            "events": latest_events,
        }

        daily_summaries = {
            d_str: self._build_daily_summary_entry(all_merged_by_date[d_str])
            for d_str in sorted_dates
        }
        latest_summary_totals = self._build_daily_summary_entry(latest_events)

        daily_payload = {
            "schema_version": "1.0.0",
            "dataset_mode": "LIVE",
            "last_updated": now_ist,
            "active_reference_date": active_ref_date,
            "rolling_window_totals": latest_summary_totals,
            "summaries_by_date": daily_summaries,
        }

        sources_payload = {
            "schema_version": "1.0.0",
            "dataset_mode": "LIVE",
            "last_updated": now_ist,
            "sources": source_health_list,
        }

        high_att = sum(1 for e in latest_events if e["priority"] == "HIGH ATTENTION")
        important = sum(1 for e in latest_events if e["priority"] == "IMPORTANT")
        connected = sum(1 for s in source_health_list if s.get("accessibility_status") == "CONNECTED")

        manifest_payload = {
            "schema_version": "1.0.0",
            "product": "MITS CORPORATE INTELLIGENCE",
            "brand": "MITS 360°",
            "dataset_mode": "LIVE",
            "last_updated": now_ist,
            "latest_events_path": "events/latest.json",
            "sources_metadata_path": "metadata/sources.json",
            "daily_summary_path": "summaries/daily.json",
            "available_dates": sorted_dates,
            "counts": {
                "total_events": len(latest_events),
                "high_attention": high_att,
                "important": important,
                "sources_connected": connected,
                "review_queue_count": pipeline_stats.get("review_queue_count", 0),
            },
        }

        for base_dir in targets:
            for d_str, d_events in all_merged_by_date.items():
                atomic_write_json(
                    base_dir / "events" / f"{d_str}.json",
                    {
                        "schema_version": "1.0.0",
                        "dataset_mode": "LIVE",
                        "notice": LIVE_NOTICE,
                        "generated_at": now_ist,
                        "last_data_refresh_at": now_ist,
                        "active_reference_date": d_str,
                        "events": d_events,
                    },
                )
            atomic_write_json(base_dir / "events" / "latest.json", latest_payload)
            atomic_write_json(base_dir / "summaries" / "daily.json", daily_payload)
            atomic_write_json(base_dir / "metadata" / "sources.json", sources_payload)
            atomic_write_json(base_dir / "manifest.json", manifest_payload)

        return {
            "processed": str(processed_path),
            "latest_events": str(self.public_root_dir / "events" / "latest.json"),
            "daily_summary": str(self.public_root_dir / "summaries" / "daily.json"),
            "sources": str(self.public_root_dir / "metadata" / "sources.json"),
            "manifest": str(self.public_root_dir / "manifest.json"),
            "eligible_latest_count": len(latest_events),
        }
