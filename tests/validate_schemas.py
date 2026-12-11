"""Phase 1 schema, data integrity, and WordPress embed validation checks."""

from pathlib import Path
import json
import re
import sys


ROOT = Path(__file__).resolve().parent.parent
IST_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+05:30$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

REQUIRED_PRIORITIES = {"HIGH ATTENTION", "IMPORTANT", "MODERATE", "LOW PRIORITY"}
REQUIRED_IMPACTS = {
    "POSITIVE CANDIDATE",
    "NEGATIVE RISK",
    "MIXED IMPACT",
    "DILUTION CHECK",
    "GOVERNANCE ALERT",
    "SHAREHOLDER EVENT",
    "INFORMATIONAL",
}
REQUIRED_SOURCE_STATUSES = {
    "CONNECTED",
    "NOT CHECKED",
    "TEMPORARILY UNAVAILABLE",
    "ACCESS RESTRICTED",
    "ERROR",
}


def load_json(rel_path: str) -> dict:
    path = ROOT / rel_path
    assert path.exists(), f"Missing file: {rel_path}"
    return json.loads(path.read_text(encoding="utf-8"))


def validate_all() -> None:
    categories_cfg = load_json("config/event_categories.json")
    sources_cfg = load_json("config/source_registry.json")
    rules_cfg = load_json("config/classification_rules.json")

    events_demo = load_json("frontend/demo-data/events-demo.json")
    sources_demo = load_json("frontend/demo-data/sources-demo.json")
    manifest_demo = load_json("frontend/demo-data/manifest-demo.json")

    assert len(categories_cfg["sectors"]) == 13, "Expected 13 sectors"
    assert len(categories_cfg["categories"]) == 29, "Expected 29 event categories"
    category_names = {c["name"] for c in categories_cfg["categories"]}
    sector_names = set(categories_cfg["sectors"])

    assert set(rules_cfg["impact_classifications"]) == REQUIRED_IMPACTS
    assert {b["label"] for b in rules_cfg["priority_bands"]} == REQUIRED_PRIORITIES

    assert events_demo["dataset_mode"] == "DEMO"
    assert IST_ISO_RE.match(events_demo["generated_at"])
    assert IST_ISO_RE.match(events_demo["last_data_refresh_at"])
    assert len(events_demo["events"]) >= 10

    seen_ids = set()
    for ev in events_demo["events"]:
        eid = ev["event_id"]
        assert eid not in seen_ids, f"Duplicate event_id: {eid}"
        seen_ids.add(eid)
        assert ev["is_demo"] is True, f"Phase 1 record {eid} must have is_demo=true"
        assert ev["sector"] in sector_names, f"Unknown sector in {eid}: {ev['sector']}"
        assert ev["event_category"] in category_names, f"Unknown category in {eid}: {ev['event_category']}"
        assert ev["priority"] in REQUIRED_PRIORITIES, f"Invalid priority in {eid}"
        assert 0 <= ev["priority_score"] <= 100, f"Invalid score in {eid}"
        assert ev["impact_classification"] in REQUIRED_IMPACTS, f"Invalid impact in {eid}"
        assert DATE_RE.match(ev["event_date"]), f"Invalid event_date in {eid}"
        assert IST_ISO_RE.match(ev["published_at"]), f"Invalid published_at IST in {eid}"
        assert IST_ISO_RE.match(ev["collected_at"]), f"Invalid collected_at IST in {eid}"
        assert IST_ISO_RE.match(ev["last_updated"]), f"Invalid last_updated IST in {eid}"
        assert ev["source_url"].startswith("https://"), f"Non-HTTPS source_url in {eid}"
        assert ev.get("original_announcement"), f"Missing original_announcement in {eid}"

    for src_group in (sources_cfg["sources"], sources_demo["sources"]):
        assert len(src_group) == 6
        for src in src_group:
            assert src["accessibility_status"] in REQUIRED_SOURCE_STATUSES
            assert src["accessibility_status"] == "NOT CHECKED", (
                f"Phase 1 source {src['source_id']} must stay NOT CHECKED"
            )
            assert src["records_collected"] == 0

    assert manifest_demo["counts"]["total_events"] == len(events_demo["events"])

    wp_embed = ROOT / "frontend" / "wordpress" / "mits-events-embed.html"
    assert wp_embed.exists(), "Missing WordPress embed HTML"
    wp_text = wp_embed.read_text(encoding="utf-8")
    assert "MITS_EVENTS_CONFIG" in wp_text
    assert "MITS_EMBEDDED_DEMO_DATA" in wp_text
    assert "mits-events-app" in wp_text
    assert wp_text.count("<style>") == 1 and wp_text.count("</style>") == 1
    assert wp_text.count("<script>") == 2 and wp_text.count("</script>") == 2

    index_html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    asset_refs = re.findall(r'(?:src|href)="((?:assets|demo-data)/[^"]+)"', index_html)
    assert len(asset_refs) >= 6, "Expected CSS, SVG, and 4 JS assets in index.html"
    for ref in asset_refs:
        assert (ROOT / "frontend" / ref).exists(), f"Missing referenced asset: {ref}"

    app_js = (ROOT / "frontend" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    dom_ids = sorted(set(re.findall(r'getElementById\("([^"]+)"\)', app_js)))
    # Exclude dynamically rendered filter IDs inside viewRoot (e.g. f-symbol)
    static_dom_ids = [i for i in dom_ids if not i.startswith("f-")]
    assert len(static_dom_ids) >= 15
    for dom_id in static_dom_ids:
        assert f'id="{dom_id}"' in index_html, f"Missing id={dom_id} in index.html"
        assert f'id="{dom_id}"' in wp_text, f"Missing id={dom_id} in WordPress embed"

    css_text = (ROOT / "frontend" / "assets" / "css" / "styles.css").read_text(encoding="utf-8")
    for bp in ("640px", "768px", "1024px", "1280px"):
        assert f"@media (min-width: {bp})" in css_text, f"Missing responsive breakpoint {bp}"
    assert "overflow-x: hidden;" in css_text

    print(
        f"PASS: Validated {len(events_demo['events'])} demo events, "
        f"{len(category_names)} categories, {len(sector_names)} sectors, "
        f"{len(sources_demo['sources'])} sources, {len(static_dom_ids)} DOM bindings, "
        f"responsive breakpoints, and WordPress embed parity."
    )


if __name__ == "__main__":
    try:
        validate_all()
    except AssertionError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
