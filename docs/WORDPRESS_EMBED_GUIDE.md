# WordPress Deployment Guide — MITS Corporate Intelligence

This guide explains how to deploy `frontend/wordpress/mits-events-embed.html` on **MITS 360°** WordPress without modifying any WordPress database tables or theme PHP files.

---

## 1. Deployment Steps (Phase 1 — Demo Mode)

1. In WordPress Admin, create or edit a Page (e.g., `/corporate-intelligence/`).
2. Choose a **Full Width / Canvas** page template (recommended in Astra, GeneratePress, Kadence, or Elementor so the terminal gets full viewport width without narrow sidebar squeezing).
3. Add a **Custom HTML** block.
4. Copy the entire contents of `frontend/wordpress/mits-events-embed.html` and paste it into the Custom HTML block.
5. Preview or Publish the page.
   - All styles are strictly scoped inside `#mits-events-app` so they will not leak into your WordPress header/footer.
   - In Phase 1, `DATA_MODE` defaults to `"DEMO"` using the embedded sample payload.

---

## 2. Switching to Live GitHub JSON (Phase 2 / Phase 3)

Once the dedicated `MITS-EVENTS` GitHub data repository is live and publishing `manifest.json`, `events/latest.json`, and `metadata/sources.json`, locate the configuration block near the top of `mits-events-embed.html`:

```javascript
window.MITS_EVENTS_CONFIG = {
  DATA_MODE: "GITHUB_JSON", // Change from "DEMO" to "GITHUB_JSON"
  GITHUB_BASE_URL: "https://raw.githubusercontent.com/<YOUR_ORG>/<YOUR_MITS_EVENTS_DATA_REPO>/main",
  FALLBACK_TO_DEMO_ON_ERROR: false // Set false in production so outages show explicit error state
};
```

Do **not** place any API keys, GitHub tokens, or secrets inside this configuration. The target GitHub data repository must be public and contain only sanitized JSON outputs.

---

## 3. Theme Compatibility Notes

- **Security / Sanitization**: If your WordPress role strips `<script>` tags in Custom HTML blocks (e.g., multisite non-super-admin), deploy via a lightweight custom shortcode plugin or Elementor HTML widget with administrator privileges.
- **No Caching Staleness**: If using WP Rocket / Cloudflare / LiteSpeed Cache, static HTML embedding works smoothly because the browser fetches fresh JSON directly from GitHub on load (and via the Refresh button).
