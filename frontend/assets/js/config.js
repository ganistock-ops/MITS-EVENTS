/**
 * MITS CORPORATE INTELLIGENCE — Frontend Configuration
 * Phase 1 uses DEMO DATA (`demo-data/`).
 * To switch to live GitHub JSON in Phase 2/3, set DATA_MODE = "GITHUB_JSON"
 * and configure GITHUB_BASE_URL to your dedicated public MITS-EVENTS data repo.
 */
(function (global) {
  "use strict";

  var defaultConfig = {
    PRODUCT_NAME: "MITS CORPORATE INTELLIGENCE",
    BRAND_NAME: "MITS 360°",
    TAGLINE: "Decode. Decide. Dominate.",
    DATA_MODE: "DEMO", // "DEMO" | "LOCAL_PUBLISHED" | "GITHUB_JSON"

    // Dedicated public GitHub repository for MITS-EVENTS (ganistock-ops/MITS-EVENTS)
    GITHUB_BASE_URL: "https://raw.githubusercontent.com/ganistock-ops/MITS-EVENTS/main",
    FALLBACK_TO_DEMO_ON_ERROR: false,

    DEMO_ENDPOINTS: {
      manifest: "demo-data/manifest-demo.json",
      events: "demo-data/events-demo.json",
      sources: "demo-data/sources-demo.json"
    },

    LOCAL_PUBLISHED_ENDPOINTS: {
      manifest: "../manifest.json",
      events: "../events/latest.json",
      summary: "../summaries/daily.json",
      sources: "../metadata/sources.json"
    },

    GITHUB_PATHS: {
      manifest: "/manifest.json",
      events: "/events/latest.json",
      summary: "/summaries/daily.json",
      sources: "/metadata/sources.json"
    },

    SECTORS: [
      "Banking",
      "IT",
      "Pharmaceuticals",
      "Auto",
      "Capital Goods",
      "Infrastructure",
      "Energy",
      "Metals",
      "FMCG",
      "Telecom",
      "Chemicals",
      "Realty",
      "Others"
    ],

    EVENT_CATEGORIES: [
      "Merger",
      "Demerger",
      "Acquisition",
      "Takeover",
      "Strategic Investment",
      "Joint Venture",
      "Fund Raising",
      "QIP",
      "Preferential Allotment",
      "Rights Issue",
      "Promoter Transactions",
      "Pledge Creation or Release",
      "Large Order Wins",
      "Contract Announcements",
      "Buyback",
      "Bonus Issue",
      "Stock Split",
      "Dividend",
      "Regulatory Developments",
      "Court and Legal Developments",
      "Management Changes",
      "Auditor Resignation or Appointment",
      "Corporate Governance",
      "Major Business Developments",
      "Material Litigation",
      "Insolvency and Resolution",
      "Credit Rating Changes",
      "Material Financial Results",
      "Other Important Announcements"
    ],

    PRIORITIES: [
      "HIGH ATTENTION",
      "IMPORTANT",
      "MODERATE",
      "LOW PRIORITY"
    ],

    IMPACT_CLASSIFICATIONS: [
      "POSITIVE CANDIDATE",
      "NEGATIVE RISK",
      "MIXED IMPACT",
      "DILUTION CHECK",
      "GOVERNANCE ALERT",
      "SHAREHOLDER EVENT",
      "INFORMATIONAL"
    ],

    EXCHANGES: ["NSE", "BSE", "NSE & BSE", "SEBI"]
  };

  // Allow host WordPress page to override via window.MITS_EVENTS_CONFIG
  var overrides = global.MITS_EVENTS_CONFIG || {};
  global.MITS_EVENTS_CONFIG = Object.assign({}, defaultConfig, overrides);
})(window);
