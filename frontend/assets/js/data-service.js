/**
 * MITS CORPORATE INTELLIGENCE — Data Service, Sanitization & IST Formatting
 */
(function (global) {
  "use strict";

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function sanitizeExternalUrl(url) {
    if (!url || typeof url !== "string") return null;
    try {
      var parsed = new URL(url.trim());
      if (parsed.protocol === "https:" || parsed.protocol === "http:") {
        return parsed.href;
      }
      return null;
    } catch (e) {
      return null;
    }
  }

  function formatIstDateTime(isoString) {
    if (!isoString) return "DATA NOT VERIFIED";
    var date = new Date(isoString);
    if (isNaN(date.getTime())) return escapeHtml(isoString);
    try {
      return (
        new Intl.DateTimeFormat("en-IN", {
          timeZone: "Asia/Kolkata",
          day: "2-digit",
          month: "short",
          year: "numeric",
          hour: "2-digit",
          minute: "2-digit",
          hour12: false
        }).format(date) + " IST"
      );
    } catch (e) {
      return escapeHtml(isoString);
    }
  }

  function formatIstDateOnly(dateString) {
    if (!dateString) return "ALL DATES";
    var normalized = /^\d{4}-\d{2}-\d{2}$/.test(dateString)
      ? dateString + "T00:00:00+05:30"
      : dateString;
    var date = new Date(normalized);
    if (isNaN(date.getTime())) return escapeHtml(dateString);
    try {
      return new Intl.DateTimeFormat("en-IN", {
        timeZone: "Asia/Kolkata",
        day: "2-digit",
        month: "short",
        year: "numeric"
      }).format(date);
    } catch (e) {
      return escapeHtml(dateString);
    }
  }

  function fetchJson(url) {
    return fetch(url, { cache: "no-store" }).then(function (resp) {
      if (!resp.ok) {
        throw new Error("HTTP " + resp.status + " fetching " + url);
      }
      return resp.json();
    });
  }

  function resolveEndpoints(cfg) {
    var params = null;
    try {
      params = new URLSearchParams(global.location.search || "");
    } catch (e) {}
    var modeOverride = params ? params.get("mode") : null;
    var activeMode =
      modeOverride === "live"
        ? "LOCAL_PUBLISHED"
        : modeOverride === "github"
        ? "GITHUB_JSON"
        : modeOverride === "demo"
        ? "DEMO"
        : cfg.DATA_MODE;

    if (activeMode === "LOCAL_PUBLISHED" && cfg.LOCAL_PUBLISHED_ENDPOINTS) {
      return {
        mode: "LOCAL_PUBLISHED",
        manifestUrl: cfg.LOCAL_PUBLISHED_ENDPOINTS.manifest,
        eventsUrl: cfg.LOCAL_PUBLISHED_ENDPOINTS.events,
        summaryUrl: cfg.LOCAL_PUBLISHED_ENDPOINTS.summary,
        sourcesUrl: cfg.LOCAL_PUBLISHED_ENDPOINTS.sources
      };
    }

    if (activeMode === "GITHUB_JSON") {
      if (!cfg.GITHUB_BASE_URL || cfg.GITHUB_BASE_URL.indexOf("<YOUR_") !== -1) {
        throw new Error(
          "GITHUB_JSON mode enabled, but GITHUB_BASE_URL is still a placeholder."
        );
      }
      var base = cfg.GITHUB_BASE_URL.replace(/\/+$/, "");
      return {
        mode: "GITHUB_JSON",
        manifestUrl: base + cfg.GITHUB_PATHS.manifest,
        eventsUrl: base + cfg.GITHUB_PATHS.events,
        summaryUrl: base + (cfg.GITHUB_PATHS.summary || "/summaries/daily.json"),
        sourcesUrl: base + cfg.GITHUB_PATHS.sources
      };
    }

    return {
      mode: "DEMO",
      manifestUrl: cfg.DEMO_ENDPOINTS.manifest,
      eventsUrl: cfg.DEMO_ENDPOINTS.events,
      summaryUrl: null,
      sourcesUrl: cfg.DEMO_ENDPOINTS.sources
    };
  }

  function loadIntelligenceBundle(cfg) {
    var endpoints;
    try {
      endpoints = resolveEndpoints(cfg);
    } catch (err) {
      return Promise.reject(err);
    }

    // Support embedded inline payload ONLY when explicitly in DEMO mode
    if (endpoints.mode === "DEMO" && global.MITS_EMBEDDED_DEMO_DATA) {
      return Promise.resolve({
        mode: "DEMO",
        manifestPayload: null,
        eventsPayload: global.MITS_EMBEDDED_DEMO_DATA.eventsPayload,
        summaryPayload: null,
        sourcesPayload: global.MITS_EMBEDDED_DEMO_DATA.sourcesPayload
      });
    }

    var fetches = [
      fetchJson(endpoints.eventsUrl),
      fetchJson(endpoints.sourcesUrl),
      endpoints.manifestUrl ? fetchJson(endpoints.manifestUrl) : Promise.resolve(null),
      endpoints.summaryUrl ? fetchJson(endpoints.summaryUrl) : Promise.resolve(null)
    ];

    return Promise.all(fetches).then(function (results) {
      var eventsPayload = results[0] || {};
      var sourcesPayload = results[1] || {};
      var manifestPayload = results[2] || null;
      var summaryPayload = results[3] || null;

      if (!Array.isArray(eventsPayload.events)) {
        throw new Error("Invalid events JSON schema: missing events array.");
      }
      if (!Array.isArray(sourcesPayload.sources)) {
        throw new Error("Invalid sources JSON schema: missing sources array.");
      }
      // Never allow demo records inside LIVE/GITHUB_JSON feeds
      if (endpoints.mode !== "DEMO") {
        var hasDemoRecord = eventsPayload.events.some(function (ev) { return ev.is_demo === true; });
        if (hasDemoRecord || eventsPayload.dataset_mode === "DEMO") {
          throw new Error("Demo data detected inside LIVE feed; rejected to protect data integrity.");
        }
      }
      return {
        mode: endpoints.mode,
        manifestPayload: manifestPayload,
        eventsPayload: eventsPayload,
        summaryPayload: summaryPayload,
        sourcesPayload: sourcesPayload
      };
    });
  }

  global.MITSDataService = {
    escapeHtml: escapeHtml,
    sanitizeExternalUrl: sanitizeExternalUrl,
    formatIstDateTime: formatIstDateTime,
    formatIstDateOnly: formatIstDateOnly,
    loadIntelligenceBundle: loadIntelligenceBundle
  };
})(window);
