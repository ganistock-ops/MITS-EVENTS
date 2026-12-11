"""Phase 3 tests: eligibility filter, atomic publishing, failure & protection scenarios."""

from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import importlib.util
import json
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.pipeline import _enrich_source_health
from backend.publishers.json_publisher import JsonPublisher
from backend.validators.eligibility_filter import ProductionEligibilityFilter


def _sample_eligible_event(eid: str, date_str: str = "2026-12-11", symbol: str = "ARIS") -> dict:
    return {
        "event_id": eid,
        "is_demo": False,
        "company_name": "Arisinfra Solutions Limited",
        "symbol": symbol,
        "bse_code": "544419",
        "isin": "INE000000001",
        "mapping_status": "VERIFIED_NSE_MASTER",
        "exchange": "NSE & BSE",
        "sector": "Infrastructure",
        "headline": "Sample Verified Listing Announcement",
        "original_announcement": "Sample Verified Listing Announcement",
        "summary": "Summary",
        "event_category": "Major Business Developments",
        "priority": "IMPORTANT",
        "priority_score": 62,
        "impact_classification": "POSITIVE CANDIDATE",
        "event_date": date_str,
        "published_at": f"{date_str}T09:00:00+05:30",
        "collected_at": f"{date_str}T09:10:00+05:30",
        "source_name": "BSE Corporate Announcements",
        "source_url": "https://www.bseindia.com/xml-data/corpfiling/AttachLive/sample.pdf",
        "duplicate_group_id": f"DUP-{eid}",
        "last_updated": f"{date_str}T09:10:00+05:30",
    }


class TestPhase3Pipeline(unittest.TestCase):
    def test_eligibility_filter_separates_unmapped_sebi(self):
        filt = ProductionEligibilityFilter()
        listed = _sample_eligible_event("MITS-EVT-1")
        bse_only = {
            **_sample_eligible_event("MITS-EVT-2", symbol=None),
            "symbol": None,
            "bse_code": "501261",
            "mapping_status": "BSE_SCRIP_ONLY",
            "exchange": "BSE",
        }
        sebi_individual = {
            **_sample_eligible_event("MITS-EVT-3", symbol=None),
            "company_name": "SEBI Regulatory Filing (Entity Unmapped)",
            "symbol": None,
            "bse_code": None,
            "mapping_status": "UNMAPPED",
            "exchange": "SEBI",
            "headline": "Appeal No. 7178 of 2026 filed by Babulal Sahu",
        }

        with tempfile.TemporaryDirectory() as tmp:
            rq_path = Path(tmp) / "review_queue.json"
            eligible, review = filt.filter_events([listed, bse_only, sebi_individual], review_queue_path=rq_path)
            self.assertEqual(len(eligible), 2)
            self.assertEqual(len(review), 1)
            self.assertIn("exclusion_reason", review[0])
            rq_data = json.loads(rq_path.read_text(encoding="utf-8"))
            self.assertEqual(rq_data["review_queue_count"], 1)

    def test_empty_data_protection_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pub = JsonPublisher(
                processed_dir=base / "processed",
                published_dir=base / "published",
                public_root_dir=base / "public",
            )
            ev1 = _sample_eligible_event("MITS-EVT-1", "2026-12-11")
            pub.publish([ev1], [], {"review_queue_count": 0})

            with self.assertRaises(RuntimeError):
                pub.publish([], [], {"review_queue_count": 0}, allow_empty_events=False)

            latest = json.loads((base / "public" / "events" / "latest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(latest["events"]), 1)

    def test_historical_daily_file_preservation_and_corrupt_json_resilience(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pub = JsonPublisher(
                processed_dir=base / "processed",
                published_dir=base / "published",
                public_root_dir=base / "public",
            )
            hist_ev = _sample_eligible_event("MITS-EVT-HIST", "2026-12-05")
            pub.publish([hist_ev], [], {"review_queue_count": 0})

            # Inject a corrupt unrelated file to confirm invalid JSON resilience
            (base / "public" / "events" / "2026-12-03.json").write_text("{CORRUPT_JSON", encoding="utf-8")

            new_ev = _sample_eligible_event("MITS-EVT-NEW", "2026-12-11")
            pub.publish([new_ev], [], {"review_queue_count": 0})

            self.assertTrue((base / "public" / "events" / "2026-12-05.json").exists())
            hist_after = json.loads((base / "public" / "events" / "2026-12-05.json").read_text(encoding="utf-8"))
            self.assertEqual(len(hist_after["events"]), 1)

            manifest = json.loads((base / "public" / "manifest.json").read_text(encoding="utf-8"))
            self.assertIn("2026-12-05", manifest["available_dates"])
            self.assertIn("2026-12-11", manifest["available_dates"])

    def test_failed_source_preserves_previous_last_successful_fetch(self):
        prev = {
            "bse-announcements": {
                "source_id": "bse-announcements",
                "last_successful_fetch": "2026-12-10T18:30:00+05:30",
                "latest_publication_detected": "2026-12-10T18:20:00",
            }
        }
        failed_bse = {
            "source_id": "bse-announcements",
            "source_name": "BSE Corporate Announcements",
            "accessibility_status": "TEMPORARILY UNAVAILABLE",
            "last_successful_fetch": None,
            "latest_publication_detected": None,
            "error_status": "ERROR",
            "last_error_message": "Simulated timeout",
        }
        enriched = _enrich_source_health(failed_bse, prev, 0, 0, 0, "2026-12-11T18:30:00+05:30")
        self.assertEqual(enriched["current_run_status"], "FAILED")
        self.assertEqual(enriched["last_successful_fetch"], "2026-12-10T18:30:00+05:30")
        self.assertEqual(enriched["latest_publication_detected"], "2026-12-10T18:20:00")

    def test_workflow_dual_schedule_yaml_and_ist_conversion(self):
        wf_path = ROOT / ".github" / "workflows" / "mits-events-daily.yml"
        self.assertTrue(wf_path.exists())
        text = wf_path.read_text(encoding="utf-8")

        if importlib.util.find_spec("yaml"):
            import yaml

            doc = yaml.safe_load(text)
            on_block = doc.get("on") or doc.get(True)
            crons = [item["cron"] for item in on_block["schedule"]]
            self.assertEqual(doc["concurrency"]["cancel-in-progress"], False)
            self.assertEqual(doc["permissions"]["contents"], "write")
            self.assertIn("workflow_dispatch", on_block)
        else:
            crons = re.findall(r'cron:\s*"([^"]+)"', text)
            self.assertIn("cancel-in-progress: false", text)
            self.assertIn("contents: write", text)
            self.assertIn("workflow_dispatch:", text)

        self.assertEqual(crons, ["0 13 * * *", "30 18 * * *"])
        ist = ZoneInfo("Asia/Kolkata")
        dt1 = datetime(2026, 12, 11, 13, 0, tzinfo=timezone.utc).astimezone(ist)
        dt2 = datetime(2026, 12, 11, 18, 30, tzinfo=timezone.utc).astimezone(ist)
        self.assertEqual(dt1.strftime("%Y-%m-%d %H:%M"), "2026-12-11 18:30")
        self.assertEqual(dt2.strftime("%Y-%m-%d %H:%M"), "2026-12-12 00:00")


if __name__ == "__main__":
    unittest.main()
