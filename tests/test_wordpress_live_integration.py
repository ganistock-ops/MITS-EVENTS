"""End-to-end WordPress embed & live GitHub JSON integration verification."""

from pathlib import Path
import json
import re
import unittest

import requests


ROOT = Path(__file__).resolve().parent.parent
WP_EMBED = ROOT / "frontend" / "wordpress" / "mits-events-embed.html"
GITHUB_BASE = "https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main"


class TestWordPressLiveIntegration(unittest.TestCase):
    def test_wordpress_embed_configuration_and_endpoints(self):
        self.assertTrue(WP_EMBED.exists(), "Missing WordPress embed HTML")
        html = WP_EMBED.read_text(encoding="utf-8")

        # Confirm GITHUB_JSON is active and demo fallback is disabled
        self.assertIn('DATA_MODE: "GITHUB_JSON"', html)
        self.assertIn(f'GITHUB_BASE_URL: "{GITHUB_BASE}"', html)
        self.assertIn("FALLBACK_TO_DEMO_ON_ERROR: false", html)

        # Confirm all 4 GitHub JSON endpoint paths are wired into config
        for ep in ('"/manifest.json"', '"/events/latest.json"', '"/summaries/daily.json"', '"/metadata/sources.json"'):
            self.assertIn(ep, html)

        # Confirm DEMO embedded data cannot trigger unless explicitly in DEMO mode
        self.assertIn('endpoints.mode === "DEMO" && global.MITS_EMBEDDED_DEMO_DATA', html)
        self.assertIn("Demo data detected inside LIVE feed; rejected to protect data integrity.", html)

    def test_live_github_json_endpoints_and_kpi_parity(self):
        manifest = requests.get(f"{GITHUB_BASE}/manifest.json", timeout=15)
        latest = requests.get(f"{GITHUB_BASE}/events/latest.json", timeout=15)
        daily = requests.get(f"{GITHUB_BASE}/summaries/daily.json", timeout=15)
        sources = requests.get(f"{GITHUB_BASE}/metadata/sources.json", timeout=15)

        for resp in (manifest, latest, daily, sources):
            self.assertEqual(resp.status_code, 200, f"Endpoint failed: {resp.url}")

        m_json = manifest.json()
        l_json = latest.json()
        d_json = daily.json()
        s_json = sources.json()

        self.assertEqual(m_json["dataset_mode"], "LIVE")
        self.assertEqual(l_json["dataset_mode"], "LIVE")
        self.assertEqual(d_json["dataset_mode"], "LIVE")
        self.assertEqual(s_json["dataset_mode"], "LIVE")

        events = l_json["events"]
        self.assertGreater(len(events), 0)
        self.assertEqual(len(events), m_json["counts"]["total_events"])

        # Confirm zero demo records inside live feed and valid IST timestamps
        ist_re = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+05:30$")
        self.assertRegex(m_json["last_updated"], ist_re)
        self.assertRegex(l_json["last_data_refresh_at"], ist_re)

        for ev in events:
            self.assertIs(ev["is_demo"], False)
            self.assertRegex(ev["published_at"], ist_re)
            self.assertTrue(ev["source_url"].startswith("https://"))

        # Verify KPI counts match frontend calculation logic
        ref_date = l_json["active_reference_date"]
        today_events = [e for e in events if e["event_date"] == ref_date]
        high_att = sum(1 for e in events if e["priority"] == "HIGH ATTENTION")
        important = sum(1 for e in events if e["priority"] == "IMPORTANT")
        self.assertEqual(high_att, m_json["counts"]["high_attention"])
        self.assertEqual(important, m_json["counts"]["important"])
        self.assertEqual(len(today_events), d_json["summaries_by_date"][ref_date]["total_events"])

        # Verify source monitoring health
        connected = [s for s in s_json["sources"] if s["accessibility_status"] == "CONNECTED"]
        self.assertEqual(len(connected), m_json["counts"]["sources_connected"])
        self.assertGreaterEqual(len(connected), 3)


if __name__ == "__main__":
    unittest.main()
