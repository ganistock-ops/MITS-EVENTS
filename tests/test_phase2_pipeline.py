"""Unit and integration verification tests for Phase 2 pipeline components."""

from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.analyzers.rule_engine import RuleBasedAnalyzer
from backend.classifiers.event_classifier import EventClassifier
from backend.normalizers.company_mapper import CompanyMapper
from backend.normalizers.deduplicator import deduplicate_events
from backend.normalizers.event_normalizer import EventNormalizer, normalize_timestamp_ist, validate_url
from backend.validators.quality_validator import QualityValidator


class TestPhase2Pipeline(unittest.TestCase):
    def test_ist_timestamp_normalization(self):
        iso_bse, d_bse, prec_bse = normalize_timestamp_ist("2026-12-11T08:47:41.293")
        self.assertEqual(iso_bse, "2026-12-11T08:47:41+05:30")
        self.assertEqual(d_bse, "2026-12-11")
        self.assertTrue(prec_bse)

        iso_nse, d_nse, prec_nse = normalize_timestamp_ist("11-Dec-2026 08:41:27")
        self.assertEqual(iso_nse, "2026-12-11T08:41:27+05:30")
        self.assertEqual(d_nse, "2026-12-11")
        self.assertTrue(prec_nse)

        iso_sebi, d_sebi, prec_sebi = normalize_timestamp_ist("10 Dec, 2026 +0530")
        self.assertEqual(iso_sebi, "2026-12-10T00:00:00+05:30")
        self.assertEqual(d_sebi, "2026-12-10")
        self.assertFalse(prec_sebi)

    def test_sebi_url_cleanup(self):
        cleaned = validate_url("https://www.sebi.gov.in/https://www.sebi.gov.in/sebi_data/test.pdf")
        self.assertEqual(cleaned, "https://www.sebi.gov.in/sebi_data/test.pdf")
        self.assertIsNone(validate_url("javascript:alert(1)"))

    def test_cross_exchange_dedup_and_non_merge(self):
        normalizer = EventNormalizer()
        bse_raw = {
            "_source_id": "bse-announcements",
            "_source_name": "BSE Corporate Announcements",
            "_raw_key": "k_bse_1",
            "_collected_at": "2026-12-11T09:05:00+05:30",
            "_resolved_filing_url": "https://www.bseindia.com/xml-data/corpfiling/AttachLive/doc1.pdf",
            "NEWSID": "doc-bse-1",
            "SCRIP_CD": 544419,
            "SLONGNAME": "ArisInfra Solutions Ltd",
            "NEWSSUB": "ArisInfra Solutions Ltd - 544419 - Press Release",
            "HEADLINE": "Arisinfra Solutions Limited has informed the Stock exchange regarding Press Release titled ''ARIS to partner with Thalia Group, targeting over Rs. 500 in annual steel distribution revenue.''",
            "DT_TM": "2026-12-11T08:47:41.293",
            "CATEGORYNAME": "Company Update",
            "SUBCATNAME": "Press Release / Media Release",
        }
        nse_raw = {
            "_source_id": "nse-rss",
            "_source_name": "NSE RSS Feeds",
            "_raw_key": "k_nse_1",
            "_collected_at": "2026-12-11T09:05:00+05:30",
            "title": "Arisinfra Solutions Limited",
            "link": "https://nsearchives.nseindia.in/corporate/ARISINFRA_PR.pdf",
            "description": 'Arisinfra Solutions Limited has informed the Exchange regarding a press release dated December 11, 2026, titled "ARIS to partner with Thalia Group, targeting over Rs. 500 in annual steel distribution revenue."',
            "pubDate": "11-Dec-2026 08:41:27",
        }
        # Distinct announcement for the SAME company on the SAME day must NOT merge
        bse_distinct = dict(bse_raw)
        bse_distinct["_raw_key"] = "k_bse_2"
        bse_distinct["NEWSID"] = "doc-bse-2"
        bse_distinct["HEADLINE"] = "Outcome of Board Meeting - Resignation of Statutory Auditor"
        bse_distinct["NEWSSUB"] = "ArisInfra Solutions Ltd - 544419 - Resignation of Statutory Auditor"

        norm_list = [
            normalizer.normalize_record(bse_raw),
            normalizer.normalize_record(nse_raw),
            normalizer.normalize_record(bse_distinct),
        ]
        deduped, merged_count = deduplicate_events(norm_list)
        self.assertEqual(merged_count, 1)
        self.assertEqual(len(deduped), 2)
        merged_pr = [e for e in deduped if "Thalia" in e["headline"]][0]
        self.assertEqual(merged_pr["exchange"], "NSE & BSE")
        self.assertEqual(len(merged_pr["alternate_sources"]), 2)

    def test_unmapped_sebi_appeals_do_not_merge(self):
        normalizer = EventNormalizer()
        s1 = normalizer.normalize_record(
            {
                "_source_id": "sebi-filings",
                "_source_name": "SEBI Corporate Filings",
                "_raw_key": "sebi_1",
                "_collected_at": "2026-12-11T09:05:00+05:30",
                "title": "Appeal No. 7178 of 2026 filed by Babulal Sahu",
                "description": "Appeal No. 7178 of 2026 filed by Babulal Sahu",
                "link": "https://www.sebi.gov.in/appeal_7178.pdf",
                "pubDate": "10 Dec, 2026 +0530",
            }
        )
        s2 = normalizer.normalize_record(
            {
                "_source_id": "sebi-filings",
                "_source_name": "SEBI Corporate Filings",
                "_raw_key": "sebi_2",
                "_collected_at": "2026-12-11T09:05:00+05:30",
                "title": "Appeal No. 7177 of 2026 filed by NOUSHAD ALI",
                "description": "Appeal No. 7177 of 2026 filed by NOUSHAD ALI",
                "link": "https://www.sebi.gov.in/appeal_7177.pdf",
                "pubDate": "10 Dec, 2026 +0530",
            }
        )
        deduped, merged_count = deduplicate_events([s1, s2])
        self.assertEqual(merged_count, 0)
        self.assertEqual(len(deduped), 2)

    def test_classifier_contradiction_guardrail(self):
        clf = EventClassifier()
        denial = clf.classify(
            {
                "headline": "Clarification on news item regarding acquisition",
                "original_announcement": "Company denies the rumour; there is no such proposal for acquisition.",
                "raw_category": "Company Update",
                "raw_subcategory": "Clarification",
            }
        )
        self.assertNotEqual(denial.event_category, "Acquisition")

        cp_redemp = clf.classify(
            {
                "headline": "Redemption of Commercial Paper",
                "original_announcement": "Company has informed the Exchange about Redemption of Commercial Paper.",
                "raw_category": "General Updates",
                "raw_subcategory": "",
            }
        )
        self.assertNotEqual(cp_redemp.event_category, "Fund Raising")

    def test_validator_logs_rejected_records(self):
        validator = QualityValidator()
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "rejected.json"
            bad = {"event_id": "BAD-1", "is_demo": True, "source_url": "ftp://invalid"}
            accepted, rejected = validator.validate_batch([bad], review_log_path=log_path)
            self.assertEqual(len(accepted), 0)
            self.assertEqual(len(rejected), 1)
            self.assertTrue(log_path.exists())

    def test_published_live_json_if_present(self):
        latest_path = ROOT / "data" / "published" / "events" / "latest.json"
        if not latest_path.exists():
            self.skipTest("Live pipeline has not been run yet.")
        payload = json.loads(latest_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["dataset_mode"], "LIVE")
        self.assertGreater(len(payload["events"]), 0)
        for ev in payload["events"]:
            self.assertFalse(ev["is_demo"])
            self.assertTrue(ev["source_url"].startswith("http"))


if __name__ == "__main__":
    unittest.main()
