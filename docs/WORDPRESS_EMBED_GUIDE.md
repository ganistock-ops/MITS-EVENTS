# WordPress Deployment Guide — MITS Corporate Intelligence

This guide explains how to deploy `frontend/wordpress/mits-events-embed.html` on **MITS 360°** WordPress without modifying any WordPress database tables or theme PHP files.

---

## 1. Pre-Configured Live Production Settings

`frontend/wordpress/mits-events-embed.html` is already configured for LIVE GitHub JSON consumption:

```javascript
window.MITS_EVENTS_CONFIG = Object.assign({}, window.MITS_EVENTS_CONFIG || {}, {
  DATA_MODE: "GITHUB_JSON",
  GITHUB_BASE_URL: "https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main",
  FALLBACK_TO_DEMO_ON_ERROR: false
});
```

- **Endpoints fetched in browser**:
  - `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/manifest.json`
  - `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/events/latest.json`
  - `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/summaries/daily.json`
  - `https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main/metadata/sources.json`
- **No Demo Fallback on Error**: `FALLBACK_TO_DEMO_ON_ERROR` is `false`. If GitHub is unreachable, the UI displays an explicit error state rather than silently showing demo data.
- **No Secrets**: Public read-only repository; zero API keys or tokens are placed in frontend code.

---

## 2. Publishing via WordPress Custom HTML Block

1. In WordPress Admin, create or edit the target Page (e.g. `/corporate-intelligence/`).
2. Select a **Full Width / Canvas** page template in your theme (Astra, GeneratePress, Kadence, or Elementor) so the terminal renders cleanly across desktop, tablet, and mobile viewports.
3. Add a **Custom HTML** block (or Elementor HTML widget).
4. Copy the entire contents of `frontend/wordpress/mits-events-embed.html` and paste it into the block.
5. **Preview** the page first to confirm:
   - Header shows `LIVE DATA` banner and `LIVE (FRESH • 3/6 Sources Connected)` status
   - `Last Data Refresh` and `Latest Exchange Publication` display in IST (`+05:30`)
   - Summary KPI cards, event cards, Sector Intelligence, and Source Monitoring render live records
6. **Publish / Update** the page when ready.

---

## 3. Theme & Cache Notes

- **CSS Isolation**: All styles are strictly scoped inside `#mits-events-app` so WordPress headers, menus, and footers are unaffected.
- **Script Permissions**: Paste with an Administrator role so WordPress does not strip `<script>` tags inside Custom HTML blocks.
- **Page Caching**: Compatible with WP Rocket / Cloudflare / LiteSpeed Cache because live JSON is fetched client-side directly from `raw.githubusercontent.com` (`cache: "no-store"`).
