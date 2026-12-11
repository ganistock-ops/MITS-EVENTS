"""Build the self-contained WordPress HTML snippet from modular frontend sources."""

from pathlib import Path
import json
import re


ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
WP_OUT = FRONTEND / "wordpress" / "mits-events-embed.html"


def build_wordpress_embed() -> Path:
    """Assemble frontend/wordpress/mits-events-embed.html with scoped CSS and embedded demo fallback."""
    index_html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    css_text = (FRONTEND / "assets" / "css" / "styles.css").read_text(encoding="utf-8")
    svg_text = (FRONTEND / "assets" / "images" / "mits-logo.svg").read_text(encoding="utf-8").strip()
    events_demo = json.loads((FRONTEND / "demo-data" / "events-demo.json").read_text(encoding="utf-8"))
    sources_demo = json.loads((FRONTEND / "demo-data" / "sources-demo.json").read_text(encoding="utf-8"))

    js_files = [
        FRONTEND / "assets" / "js" / "config.js",
        FRONTEND / "assets" / "js" / "data-service.js",
        FRONTEND / "assets" / "js" / "engine-utils.js",
        FRONTEND / "assets" / "js" / "app.js",
    ]
    js_bundle = "\n\n".join(p.read_text(encoding="utf-8") for p in js_files)

    # Extract #mits-events-app markup cleanly from index.html
    match = re.search(
        r'(<div id="mits-events-app".*?</div>\s*)\s*<script src="assets/js/config\.js">',
        index_html,
        flags=re.DOTALL,
    )
    if not match:
        raise RuntimeError("Could not locate #mits-events-app container inside frontend/index.html")
    app_markup = match.group(1).strip()

    # Replace external relative SVG path with inline SVG so WordPress never hits a 404
    app_markup = re.sub(
        r'<img src="assets/images/mits-logo\.svg"[^>]*>',
        svg_text.replace('<svg ', '<svg class="mits-brand__logo" width="40" height="40" '),
        app_markup,
    )

    # Strip outer html, body rule so WordPress host theme margins/background stay untouched
    scoped_css = re.sub(
        r"html,\s*body\s*\{[^}]*\}\s*",
        "",
        css_text,
        flags=re.DOTALL,
    )

    # Prevent accidental </script> termination inside JSON
    embedded_demo_json = json.dumps(
        {
            "eventsPayload": events_demo,
            "sourcesPayload": sources_demo,
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    output = f"""<!-- =========================================================================
     MITS CORPORATE INTELLIGENCE (MITS 360°) — WordPress Standalone Embed
     Paste into a WordPress Custom HTML block (Full-Width page template).
     Generated from frontend/ modular sources via tests/build_wp_embed.py.
     ========================================================================= -->
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />

<style>
{scoped_css}
</style>

{app_markup}

<script>
/* Production GitHub JSON Configuration (ganistock-ops/MITS-EVENTS)
   FALLBACK_TO_DEMO_ON_ERROR is false so live outages display an explicit error
   instead of silently rendering demo records. */
window.MITS_EVENTS_CONFIG = Object.assign({{}}, window.MITS_EVENTS_CONFIG || {{}}, {{
  DATA_MODE: "GITHUB_JSON",
  GITHUB_BASE_URL: "https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main",
  FALLBACK_TO_DEMO_ON_ERROR: false
}});

/* Embedded DEMO DATA (only used when DATA_MODE is explicitly set to "DEMO" or ?mode=demo) */
window.MITS_EMBEDDED_DEMO_DATA = {embedded_demo_json};
</script>

<script>
{js_bundle}
</script>
"""
    WP_OUT.parent.mkdir(parents=True, exist_ok=True)
    WP_OUT.write_text(output, encoding="utf-8")
    return WP_OUT


if __name__ == "__main__":
    out_path = build_wordpress_embed()
    print(f"Generated WordPress embed: {out_path} ({out_path.stat().st_size} bytes)")
