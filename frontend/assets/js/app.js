/**
 * MITS CORPORATE INTELLIGENCE — Terminal Application Controller
 */
(function (global) {
  "use strict";

  var cfg = global.MITS_EVENTS_CONFIG;
  var ds = global.MITSDataService;
  var eng = global.MITSEngineUtils;
  var esc = ds.escapeHtml;

  var state = {
    activeView: "dashboard",
    events: [],
    sources: [],
    metadata: {},
    manifest: null,
    summary: null,
    mode: "DEMO",
    filters: {
      search: "",
      date: "ALL",
      category: "ALL",
      sector: "ALL",
      priority: "ALL",
      impact: "ALL",
      exchange: "ALL",
      company: "ALL",
      symbol: ""
    },
    mobileFiltersExpanded: false,
    selectedEventId: null
  };

  var dom = {};

  function cacheDom() {
    dom.modeBanner = document.getElementById("mits-mode-banner");
    dom.modePill = document.getElementById("mits-mode-pill");
    dom.modeText = document.getElementById("mits-mode-text");
    dom.statusDot = document.getElementById("mits-status-dot");
    dom.statusLabel = document.getElementById("mits-data-status-label");
    dom.refreshBtn = document.getElementById("mits-refresh-btn");
    dom.refreshIcon = document.getElementById("mits-refresh-icon");
    dom.refreshText = document.getElementById("mits-refresh-text");

    dom.tsEventDate = document.getElementById("mits-ts-event-date");
    dom.tsPublished = document.getElementById("mits-ts-published");
    dom.tsRefresh = document.getElementById("mits-ts-refresh");

    dom.globalSearch = document.getElementById("mits-global-search");
    dom.globalDate = document.getElementById("mits-global-date");
    dom.globalCategory = document.getElementById("mits-global-category");

    dom.loading = document.getElementById("mits-state-loading");
    dom.error = document.getElementById("mits-state-error");
    dom.errorMsg = document.getElementById("mits-error-message");
    dom.retryBtn = document.getElementById("mits-retry-btn");
    dom.viewRoot = document.getElementById("mits-view-root");
    dom.footerMeta = document.getElementById("mits-footer-meta");

    dom.modalBackdrop = document.getElementById("mits-modal-backdrop");
    dom.modalBadges = document.getElementById("mits-modal-badges");
    dom.modalTitle = document.getElementById("mits-modal-title");
    dom.modalSubtitle = document.getElementById("mits-modal-subtitle");
    dom.modalBody = document.getElementById("mits-modal-body");
    dom.modalClose = document.getElementById("mits-modal-close");
  }

  function populateGlobalSelects() {
    var dates = eng.getUniqueDates(state.events);
    var dateHtml = '<option value="ALL">All Dates (' + dates.length + ")</option>";
    dates.forEach(function (d) {
      dateHtml +=
        '<option value="' +
        esc(d) +
        '"' +
        (state.filters.date === d ? " selected" : "") +
        ">" +
        esc(ds.formatIstDateOnly(d)) +
        " (" +
        esc(d) +
        ")</option>";
    });
    dom.globalDate.innerHTML = dateHtml;

    var catHtml = '<option value="ALL">All Categories (29)</option>';
    cfg.EVENT_CATEGORIES.forEach(function (c) {
      catHtml +=
        '<option value="' +
        esc(c) +
        '"' +
        (state.filters.category === c ? " selected" : "") +
        ">" +
        esc(c) +
        "</option>";
    });
    dom.globalCategory.innerHTML = catHtml;
  }

  function updateHeaderTelemetry(filteredEvents) {
    var isDemo = state.mode === "DEMO" || state.metadata.dataset_mode === "DEMO";
    var refreshIso =
      (state.manifest && state.manifest.last_updated) ||
      state.metadata.last_data_refresh_at ||
      state.metadata.generated_at;

    var freshnessLabel = "FRESH";
    var isStale = false;
    if (!isDemo && refreshIso) {
      var ageHours = (Date.now() - new Date(refreshIso).getTime()) / 3600000;
      if (!isNaN(ageHours) && ageHours > 26) {
        isStale = true;
        freshnessLabel = "STALE (>" + Math.floor(ageHours) + "h)";
      }
    }

    var connectedCount = state.sources.filter(function (s) {
      return s.accessibility_status === "CONNECTED";
    }).length;
    var sourceHealthText = state.sources.length
      ? connectedCount + "/" + state.sources.length + " Sources Connected"
      : "Sources N/A";

    dom.modeBanner.className = "mits-banner " + (isDemo || isStale ? "mits-banner--demo" : "mits-banner--live");
    dom.modePill.textContent = isDemo ? "DEMO DATA" : isStale ? "STALE LIVE DATA" : "LIVE DATA";
    dom.modeText.textContent =
      (isStale ? "[STALE FEED WARNING] " : "") +
      (state.metadata.notice ||
        (isDemo
          ? "Phase 1 Schema & UI Preview — Illustrative sample records only."
          : "Public exchange corporate disclosure feed published via MITS-EVENTS GitHub pipeline."));

    dom.statusDot.className =
      "mits-status-dot " + (isDemo || isStale ? "" : "mits-status-dot--live");
    dom.statusLabel.textContent = isDemo
      ? "DEMO MODE (DEV)"
      : "LIVE (" + freshnessLabel + " • " + sourceHealthText + ")";

    var eventDateDisplay =
      state.filters.date !== "ALL"
        ? ds.formatIstDateOnly(state.filters.date) + " (" + state.filters.date + ")"
        : state.metadata.active_reference_date
        ? "All Dates (Latest: " + ds.formatIstDateOnly(state.metadata.active_reference_date) + ")"
        : "All Dates";
    dom.tsEventDate.textContent = eventDateDisplay;

    var latestPub = eng.getLatestPublishedTimestamp(
      filteredEvents.length > 0 ? filteredEvents : state.events
    );
    dom.tsPublished.textContent = latestPub ? ds.formatIstDateTime(latestPub) : "DATA NOT VERIFIED";
    dom.tsRefresh.textContent = ds.formatIstDateTime(refreshIso);

    dom.footerMeta.textContent =
      "Schema v" +
      (state.metadata.schema_version || "1.0.0") +
      " • " +
      (isDemo ? "Demo Mode" : state.mode + " • " + sourceHealthText);
  }

  function renderValueOrUnverified(val) {
    if (!val || val === "DATA NOT VERIFIED") {
      return '<span class="mits-pill mits-pill--unverified">DATA NOT VERIFIED</span>';
    }
    return esc(val);
  }

  function renderSourceLink(url, sourceName, label) {
    var safeUrl = ds.sanitizeExternalUrl(url);
    var linkText = label || sourceName || "Original Filing";
    if (!safeUrl) {
      return '<span class="mits-pill mits-pill--unverified">Source URL Unavailable</span>';
    }
    return (
      '<a class="mits-btn mits-btn--ghost" href="' +
      esc(safeUrl) +
      '" target="_blank" rel="noopener noreferrer">' +
      esc(linkText) +
      " ↗</a>"
    );
  }

  function renderEventCard(ev, options) {
    options = options || {};
    var symBadge = ev.symbol
      ? '<span class="mits-pill mits-pill--symbol">' + esc(ev.symbol) + "</span>"
      : ev.bse_code
      ? '<span class="mits-pill mits-pill--symbol">BSE:' + esc(ev.bse_code) + "</span>"
      : '<span class="mits-pill mits-pill--unverified">SYMBOL N/A</span>';
    var demoBadge = ev.is_demo ? '<span class="mits-pill mits-pill--demo">DEMO</span>' : "";
    var priClass = eng.getPriorityPillClass(ev.priority);
    var impClass = eng.getImpactPillClass(ev.impact_classification);

    var evidenceHtml = "";
    if (options.showEvidence && Array.isArray(ev.high_priority_rationale) && ev.high_priority_rationale.length) {
      var f = ev.facts || {};
      evidenceHtml =
        '<div class="mits-kv-strip">' +
        '<div><div class="mits-kv-item__k">Deal / Order Value</div><div class="mits-kv-item__v">' +
        renderValueOrUnverified(
          f.order_value && f.order_value !== "Not Applicable"
            ? f.order_value
            : f.deal_value && f.deal_value !== "Not Applicable"
            ? f.deal_value
            : f.financial_exposure
        ) +
        "</div></div>" +
        '<div><div class="mits-kv-item__k">Revenue / Dilution Context</div><div class="mits-kv-item__v">' +
        renderValueOrUnverified(
          f.equity_dilution_pct && f.equity_dilution_pct !== "Not Applicable" && f.equity_dilution_pct !== "0%"
            ? f.equity_dilution_pct
            : f.revenue_comparison && f.revenue_comparison !== "Not Applicable"
            ? f.revenue_comparison
            : f.promoter_holding_change
        ) +
        "</div></div>" +
        "</div>" +
        '<ul class="mits-evidence-list">' +
        ev.high_priority_rationale
          .map(function (r) {
            return "<li>" + esc(r) + "</li>";
          })
          .join("") +
        "</ul>";
    }

    return (
      '<article class="mits-event-card">' +
      '<div class="mits-event-card__top">' +
      '<div class="mits-event-card__company-block">' +
      '<div class="mits-event-card__company-row">' +
      symBadge +
      '<span class="mits-event-card__company">' +
      esc(ev.company_name) +
      "</span>" +
      demoBadge +
      "</div>" +
      '<div class="mits-event-card__meta-line">' +
      "<span>" +
      esc(ev.sector) +
      "</span>" +
      "<span>•</span>" +
      "<span>" +
      esc(ev.event_category) +
      "</span>" +
      "<span>•</span>" +
      '<span class="mits-mono">' +
      esc(ev.exchange) +
      "</span>" +
      "</div>" +
      "</div>" +
      '<div class="mits-score-box" title="Internal deterministic priority score (not a price prediction)">' +
      "<span>Score</span><strong>" +
      esc(ev.priority_score) +
      "</strong>" +
      "</div>" +
      "</div>" +
      '<div class="mits-event-card__badges">' +
      '<span class="mits-pill ' +
      priClass +
      '">' +
      esc(ev.priority) +
      "</span>" +
      '<span class="mits-pill ' +
      impClass +
      '">' +
      esc(ev.impact_classification) +
      "</span>" +
      "</div>" +
      '<h3 class="mits-event-card__headline">' +
      esc(ev.headline) +
      "</h3>" +
      '<p class="mits-event-card__summary">' +
      esc(ev.summary) +
      "</p>" +
      evidenceHtml +
      '<div class="mits-event-card__footer">' +
      '<div class="mits-event-card__time mits-mono">' +
      "Pub: " +
      esc(ds.formatIstDateTime(ev.published_at)) +
      "</div>" +
      '<div class="mits-event-card__actions">' +
      renderSourceLink(ev.source_url, ev.source_name, "Filing Source") +
      '<button type="button" class="mits-btn mits-btn--primary" data-open-event="' +
      esc(ev.event_id) +
      '">View Details</button>' +
      "</div>" +
      "</div>" +
      "</article>"
    );
  }

  function renderEmptyState(title, message, showReset) {
    return (
      '<section class="mits-state-panel">' +
      "<h2>" +
      esc(title) +
      "</h2>" +
      "<p>" +
      esc(message) +
      "</p>" +
      (showReset
        ? '<button type="button" class="mits-btn mits-btn--primary" data-action="reset-filters">Clear Active Filters</button>'
        : "") +
      "</section>"
    );
  }

  function renderSectorCards(sectorRows, maxCount) {
    var rows = maxCount ? sectorRows.slice(0, maxCount) : sectorRows;
    var maxEvents = Math.max.apply(
      null,
      rows.map(function (r) {
        return r.totalEvents || 1;
      })
    );

    return (
      '<div class="mits-sector-grid">' +
      rows
        .map(function (sec) {
          var pct = Math.round(((sec.totalEvents || 0) / (maxEvents || 1)) * 100);
          var companiesText = sec.relevantCompanies.length
            ? sec.relevantCompanies.join(", ")
            : "No disclosures in current filter";
          var devText = sec.majorDevelopments.length
            ? sec.majorDevelopments
                .map(function (d) {
                  return esc(d.symbol) + " (" + esc(d.category) + ")";
                })
                .join(" • ")
            : "No major developments";

          return (
            '<article class="mits-sector-card">' +
            '<div class="mits-sector-card__head">' +
            '<span class="mits-sector-card__name">' +
            esc(sec.sector) +
            "</span>" +
            '<div class="mits-sector-card__counts">' +
            "<span>" +
            esc(sec.totalEvents) +
            " ev</span>" +
            '<span style="color:#fb7185">' +
            esc(sec.highPriorityEvents) +
            " high</span>" +
            "</div>" +
            "</div>" +
            '<div class="mits-bar-track"><div class="mits-bar-fill" style="width:' +
            pct +
            '%"></div></div>' +
            '<div class="mits-sector-card__body">' +
            "<div><strong>Companies:</strong> " +
            esc(companiesText) +
            "</div>" +
            "<div><strong>Key Activity:</strong> " +
            devText +
            "</div>" +
            "</div>" +
            '<div style="margin-top:auto;">' +
            '<button type="button" class="mits-btn mits-btn--ghost" data-filter-sector="' +
            esc(sec.sector) +
            '">Inspect Sector Events →</button>' +
            "</div>" +
            "</article>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function renderDashboardView(filteredEvents) {
    var refDate =
      state.filters.date !== "ALL"
        ? state.filters.date
        : state.metadata.active_reference_date || eng.getUniqueDates(state.events)[0];
    var m = eng.computeDashboardMetrics(filteredEvents, refDate);

    var kpiHtml =
      '<section class="mits-section" aria-label="Intelligence Summary Metrics">' +
      '<div class="mits-kpi-grid">' +
      '<div class="mits-kpi-card mits-kpi-card--cyan">' +
      '<span class="mits-kpi-card__label">Total Events (' +
      esc(m.referenceDate ? ds.formatIstDateOnly(m.referenceDate) : "Today") +
      ")</span>" +
      '<span class="mits-kpi-card__value">' +
      esc(m.totalEventsToday) +
      "</span>" +
      '<span class="mits-kpi-card__meta">' +
      esc(m.totalInView) +
      " total in active filter</span>" +
      "</div>" +
      '<div class="mits-kpi-card mits-kpi-card--danger">' +
      '<span class="mits-kpi-card__label">High Impact Events</span>' +
      '<span class="mits-kpi-card__value">' +
      esc(m.highImpactCount) +
      "</span>" +
      '<span class="mits-kpi-card__meta">HIGH ATTENTION tier</span>' +
      "</div>" +
      '<div class="mits-kpi-card mits-kpi-card--positive">' +
      '<span class="mits-kpi-card__label">Positive Candidates</span>' +
      '<span class="mits-kpi-card__value">' +
      esc(m.positiveCandidatesCount) +
      "</span>" +
      '<span class="mits-kpi-card__meta">Rule-based positive signal</span>' +
      "</div>" +
      '<div class="mits-kpi-card mits-kpi-card--warning">' +
      '<span class="mits-kpi-card__label">Risk Alerts</span>' +
      '<span class="mits-kpi-card__value">' +
      esc(m.riskAlertsCount) +
      "</span>" +
      '<span class="mits-kpi-card__meta">Risk, Governance &amp; Dilution</span>' +
      "</div>" +
      '<div class="mits-kpi-card mits-kpi-card--teal">' +
      '<span class="mits-kpi-card__label">Shareholder Events</span>' +
      '<span class="mits-kpi-card__value">' +
      esc(m.shareholderEventsCount) +
      "</span>" +
      '<span class="mits-kpi-card__meta">Buyback, Dividend, Split, Bonus</span>' +
      "</div>" +
      '<div class="mits-kpi-card mits-kpi-card--slate">' +
      '<span class="mits-kpi-card__label">Active Sectors</span>' +
      '<span class="mits-kpi-card__value">' +
      esc(m.activeSectorsCount) +
      "</span>" +
      '<span class="mits-kpi-card__meta">Out of ' +
      esc(cfg.SECTORS.length) +
      " tracked sectors</span>" +
      "</div>" +
      "</div>" +
      "</section>";

    var topEvents = filteredEvents
      .slice()
      .sort(function (a, b) {
        return (b.priority_score || 0) - (a.priority_score || 0);
      })
      .slice(0, 6);

    var eventsSectionHtml =
      '<section class="mits-section">' +
      '<div class="mits-section-header">' +
      "<div>" +
      '<h2 class="mits-section-title">Today\'s Important Events</h2>' +
      '<p class="mits-section-subtitle">Ranked by transparent rule-based materiality score with original filing source links.</p>' +
      "</div>" +
      '<button type="button" class="mits-btn mits-btn--ghost" data-nav-jump="events">View All Corporate Events →</button>' +
      "</div>" +
      (topEvents.length
        ? '<div class="mits-cards-grid">' +
          topEvents
            .map(function (ev) {
              return renderEventCard(ev, { showEvidence: false });
            })
            .join("") +
          "</div>"
        : renderEmptyState(
            "No Matching Events",
            "No corporate events match your current search or filter criteria.",
            true
          )) +
      "</section>";

    var legendHtml =
      '<section class="mits-section">' +
      '<div class="mits-legend-box">' +
      "<div>" +
      '<h3 class="mits-legend-group__title">Event Priority Categories (Internal Classification)</h3>' +
      '<div class="mits-legend-pills">' +
      cfg.PRIORITIES.map(function (p) {
        return '<span class="mits-pill ' + eng.getPriorityPillClass(p) + '">' + esc(p) + "</span>";
      }).join("") +
      "</div>" +
      '<p class="mits-disclaimer-note">Priority labels measure disclosure materiality, not guaranteed stock-price movement.</p>' +
      "</div>" +
      "<div>" +
      '<h3 class="mits-legend-group__title">Market Impact Classification Taxonomy</h3>' +
      '<div class="mits-legend-pills">' +
      cfg.IMPACT_CLASSIFICATIONS.map(function (c) {
        return '<span class="mits-pill ' + eng.getImpactPillClass(c) + '">' + esc(c) + "</span>";
      }).join("") +
      "</div>" +
      '<p class="mits-disclaimer-note">Unclear or balanced disclosures remain MIXED IMPACT or INFORMATIONAL.</p>' +
      "</div>" +
      "</div>" +
      "</section>";

    var sectorRows = eng.computeSectorIntelligence(filteredEvents, cfg.SECTORS);
    var sectorSectionHtml =
      '<section class="mits-section">' +
      '<div class="mits-section-header">' +
      "<div>" +
      '<h2 class="mits-section-title">Sector Intelligence Snapshot</h2>' +
      '<p class="mits-section-subtitle">Event concentration across NSE/BSE sectors (disclosure volume only; no price-return claims).</p>' +
      "</div>" +
      '<button type="button" class="mits-btn mits-btn--ghost" data-nav-jump="sectors">Open Full Sector Matrix →</button>' +
      "</div>" +
      renderSectorCards(sectorRows, 8) +
      "</section>";

    return kpiHtml + eventsSectionHtml + legendHtml + sectorSectionHtml;
  }

  function renderAllEventsView(filteredEvents) {
    var uniqueCompanies = [];
    var companySet = {};
    state.events.forEach(function (ev) {
      if (ev.company_name && !companySet[ev.company_name]) {
        companySet[ev.company_name] = true;
        uniqueCompanies.push(ev.company_name);
      }
    });
    uniqueCompanies.sort();

    var filtersHtml =
      '<section class="mits-filter-panel">' +
      '<div class="mits-filter-panel__head">' +
      "<div>" +
      '<h2 class="mits-section-title" style="font-size:14px;">All Corporate Events (' +
      esc(filteredEvents.length) +
      ")</h2>" +
      '<p class="mits-section-subtitle">29 expandable disclosure categories • Cross-exchange deduplicated view</p>' +
      "</div>" +
      '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
      '<button type="button" class="mits-btn mits-btn--ghost mits-filter-toggle" data-action="toggle-filters">' +
      (state.mobileFiltersExpanded ? "Hide Filters ▲" : "Filters ▼") +
      "</button>" +
      '<button type="button" class="mits-btn mits-btn--ghost" data-action="reset-filters">Reset</button>' +
      "</div>" +
      "</div>" +
      '<div class="mits-filter-grid ' +
      (state.mobileFiltersExpanded ? "" : "is-collapsed") +
      '">' +
      '<div class="mits-field"><label for="f-company">Company</label><select id="f-company" class="mits-select" data-filter="company"><option value="ALL">All Companies</option>' +
      uniqueCompanies
        .map(function (c) {
          return (
            '<option value="' +
            esc(c) +
            '"' +
            (state.filters.company === c ? " selected" : "") +
            ">" +
            esc(c) +
            "</option>"
          );
        })
        .join("") +
      "</select></div>" +
      '<div class="mits-field"><label for="f-symbol">Stock Symbol</label><input id="f-symbol" type="text" class="mits-input" data-filter="symbol" placeholder="e.g. LT, DIXON" value="' +
      esc(state.filters.symbol) +
      '" /></div>' +
      '<div class="mits-field"><label for="f-sector">Sector</label><select id="f-sector" class="mits-select" data-filter="sector"><option value="ALL">All Sectors</option>' +
      cfg.SECTORS.map(function (s) {
        return (
          '<option value="' +
          esc(s) +
          '"' +
          (state.filters.sector === s ? " selected" : "") +
          ">" +
          esc(s) +
          "</option>"
        );
      }).join("") +
      "</select></div>" +
      '<div class="mits-field"><label for="f-priority">Priority</label><select id="f-priority" class="mits-select" data-filter="priority"><option value="ALL">All Priorities</option>' +
      cfg.PRIORITIES.map(function (p) {
        return (
          '<option value="' +
          esc(p) +
          '"' +
          (state.filters.priority === p ? " selected" : "") +
          ">" +
          esc(p) +
          "</option>"
        );
      }).join("") +
      "</select></div>" +
      '<div class="mits-field"><label for="f-impact">Impact Classification</label><select id="f-impact" class="mits-select" data-filter="impact"><option value="ALL">All Classifications</option>' +
      cfg.IMPACT_CLASSIFICATIONS.map(function (i) {
        return (
          '<option value="' +
          esc(i) +
          '"' +
          (state.filters.impact === i ? " selected" : "") +
          ">" +
          esc(i) +
          "</option>"
        );
      }).join("") +
      "</select></div>" +
      '<div class="mits-field"><label for="f-exchange">Exchange</label><select id="f-exchange" class="mits-select" data-filter="exchange"><option value="ALL">All Exchanges</option>' +
      cfg.EXCHANGES.map(function (x) {
        return (
          '<option value="' +
          esc(x) +
          '"' +
          (state.filters.exchange === x ? " selected" : "") +
          ">" +
          esc(x) +
          "</option>"
        );
      }).join("") +
      "</select></div>" +
      '<div class="mits-field"><label for="f-date">Date</label><select id="f-date" class="mits-select" data-filter="date"><option value="ALL">All Dates</option>' +
      eng.getUniqueDates(state.events)
        .map(function (d) {
          return (
            '<option value="' +
            esc(d) +
            '"' +
            (state.filters.date === d ? " selected" : "") +
            ">" +
            esc(d) +
            "</option>"
          );
        })
        .join("") +
      "</select></div>" +
      '<div class="mits-field"><label for="f-category">Event Category</label><select id="f-category" class="mits-select" data-filter="category"><option value="ALL">All Categories</option>' +
      cfg.EVENT_CATEGORIES.map(function (cat) {
        return (
          '<option value="' +
          esc(cat) +
          '"' +
          (state.filters.category === cat ? " selected" : "") +
          ">" +
          esc(cat) +
          "</option>"
        );
      }).join("") +
      "</select></div>" +
      "</div>" +
      "</section>";

    if (!filteredEvents.length) {
      return (
        filtersHtml +
        renderEmptyState(
          "No Corporate Events Found",
          "Try clearing one or more filters to view all sample corporate disclosures.",
          true
        )
      );
    }

    var tableRowsHtml = filteredEvents
      .map(function (ev) {
        return (
          "<tr>" +
          '<td class="mits-mono">' +
          esc(ev.event_date) +
          '<div style="font-size:11px;color:#64748b;">' +
          esc(ds.formatIstDateTime(ev.published_at)) +
          "</div></td>" +
          "<td><strong>" +
          esc(ev.symbol || "N/A") +
          '</strong><div style="font-size:12px;color:#94a3b8;">' +
          esc(ev.company_name) +
          "</div></td>" +
          "<td>" +
          esc(ev.sector) +
          '<div style="font-size:11px;color:#64748b;">' +
          esc(ev.exchange) +
          "</div></td>" +
          "<td><div>" +
          esc(ev.event_category) +
          '</div><div style="font-size:12px;color:#cbd5e1;margin-top:3px;">' +
          esc(ev.headline) +
          "</div></td>" +
          '<td><span class="mits-pill ' +
          eng.getPriorityPillClass(ev.priority) +
          '">' +
          esc(ev.priority) +
          '</span><div class="mits-mono" style="font-size:11px;margin-top:4px;color:#94a3b8;">Score: ' +
          esc(ev.priority_score) +
          "</div></td>" +
          '<td><span class="mits-pill ' +
          eng.getImpactPillClass(ev.impact_classification) +
          '">' +
          esc(ev.impact_classification) +
          "</span></td>" +
          '<td style="white-space:nowrap;"><div style="display:flex;gap:6px;">' +
          renderSourceLink(ev.source_url, ev.source_name, "Source") +
          '<button type="button" class="mits-btn mits-btn--primary" data-open-event="' +
          esc(ev.event_id) +
          '">Details</button>' +
          "</div></td>" +
          "</tr>"
        );
      })
      .join("");

    var mobileCardsHtml = filteredEvents
      .map(function (ev) {
        return renderEventCard(ev, { showEvidence: false });
      })
      .join("");

    return (
      filtersHtml +
      '<div class="mits-table-wrap">' +
      '<table class="mits-table">' +
      "<thead><tr>" +
      "<th>Date / Published (IST)</th>" +
      "<th>Symbol &amp; Company</th>" +
      "<th>Sector / Exch</th>" +
      "<th>Category &amp; Headline</th>" +
      "<th>Priority</th>" +
      "<th>Impact</th>" +
      "<th>Actions</th>" +
      "</tr></thead>" +
      "<tbody>" +
      tableRowsHtml +
      "</tbody>" +
      "</table>" +
      "</div>" +
      '<div class="mits-mobile-list">' +
      mobileCardsHtml +
      "</div>"
    );
  }

  function renderHighImpactView(filteredEvents) {
    var highEvents = filteredEvents
      .filter(function (ev) {
        return ev.priority === "HIGH ATTENTION";
      })
      .sort(function (a, b) {
        return (b.priority_score || 0) - (a.priority_score || 0);
      });

    var headerHtml =
      '<section class="mits-section">' +
      '<div class="mits-section-header">' +
      "<div>" +
      '<h2 class="mits-section-title">High Impact Events — Evidence &amp; Rationale</h2>' +
      '<p class="mits-section-subtitle">Events are escalated only on verified quantitative or governance triggers — never on headline wording alone. Missing inputs show DATA NOT VERIFIED.</p>' +
      "</div>" +
      "</div>";

    if (!highEvents.length) {
      return (
        headerHtml +
        renderEmptyState(
          "No High Attention Events in Current Filter",
          "Adjust your search, date, or category filters to inspect high-priority disclosures.",
          true
        ) +
        "</section>"
      );
    }

    return (
      headerHtml +
      '<div class="mits-cards-grid">' +
      highEvents
        .map(function (ev) {
          return renderEventCard(ev, { showEvidence: true });
        })
        .join("") +
      "</div></section>"
    );
  }

  function renderSectorsView(filteredEvents) {
    var sectorRows = eng.computeSectorIntelligence(filteredEvents, cfg.SECTORS);
    return (
      '<section class="mits-section">' +
      '<div class="mits-section-header">' +
      "<div>" +
      '<h2 class="mits-section-title">Sector Intelligence Matrix (' +
      esc(cfg.SECTORS.length) +
      " Sectors)</h2>" +
      '<p class="mits-section-subtitle">Tracks announcement density, high-priority filings, and active companies per sector without unverified performance claims.</p>' +
      "</div>" +
      "</div>" +
      renderSectorCards(sectorRows) +
      "</section>"
    );
  }

  function renderSourcesView() {
    var headerHtml =
      '<section class="mits-section">' +
      '<div class="mits-section-header">' +
      "<div>" +
      '<h2 class="mits-section-title">Source Monitoring &amp; Phase 2 Readiness</h2>' +
      '<p class="mits-section-subtitle">Phase 1 intentionally keeps all planned public sources as NOT CHECKED. No live scraping or anti-bot bypass is active.</p>' +
      "</div>" +
      "</div>";

    if (!state.sources.length) {
      return headerHtml + renderEmptyState("No Sources Configured", "Source registry returned 0 entries.", false) + "</section>";
    }

    return (
      headerHtml +
      '<div class="mits-source-grid">' +
      state.sources
        .map(function (src) {
          var statusClass = eng.getSourceStatusPillClass(src.accessibility_status);
          return (
            '<article class="mits-source-card">' +
            '<div class="mits-source-card__head">' +
            "<div>" +
            '<h3 class="mits-source-card__title">' +
            esc(src.source_name) +
            "</h3>" +
            '<div class="mits-source-card__type">' +
            esc(src.source_type) +
            "</div>" +
            "</div>" +
            '<span class="mits-pill ' +
            statusClass +
            '">' +
            esc(src.accessibility_status) +
            "</span>" +
            "</div>" +
            '<div class="mits-source-meta">' +
            '<div><div class="mits-kv-item__k">Last Successful Fetch</div><div class="mits-mono">' +
            esc(src.last_successful_fetch ? ds.formatIstDateTime(src.last_successful_fetch) : "Not run") +
            "</div></div>" +
            '<div><div class="mits-kv-item__k">Latest Pub Detected</div><div class="mits-mono">' +
            esc(src.latest_publication_detected ? ds.formatIstDateTime(src.latest_publication_detected) : "Not checked") +
            "</div></div>" +
            '<div><div class="mits-kv-item__k">Retrieved / Eligible / Held</div><div class="mits-mono">' +
            esc(src.records_retrieved != null ? src.records_retrieved : src.records_collected) +
            " / " +
            esc(src.records_accepted != null ? src.records_accepted : "—") +
            " / " +
            esc(src.records_rejected != null ? src.records_rejected : "—") +
            "</div></div>" +
            '<div><div class="mits-kv-item__k">Run Status / Error</div><div class="mits-mono">' +
            esc((src.current_run_status || "—") + " (" + (src.error_status || "NONE") + ")") +
            "</div></div>" +
            "</div>" +
            '<div style="font-size:12px;color:#94a3b8;"><strong>Last Error:</strong> ' +
            esc(src.last_error_message || "None") +
            "</div>" +
            '<div style="font-size:12px;color:#cbd5e1;"><strong>Phase 2 Gate:</strong> ' +
            esc(src.phase2_verification_notes) +
            "</div>" +
            '<div style="margin-top:auto;">' +
            renderSourceLink(src.official_url, src.source_name, "Official Portal") +
            "</div>" +
            "</article>"
          );
        })
        .join("") +
      "</div></section>"
    );
  }

  function render() {
    var filtered = eng.filterEvents(state.events, state.filters);
    updateHeaderTelemetry(filtered);

    var html = "";
    if (state.activeView === "dashboard") {
      html = renderDashboardView(filtered);
    } else if (state.activeView === "events") {
      html = renderAllEventsView(filtered);
    } else if (state.activeView === "high-impact") {
      html = renderHighImpactView(filtered);
    } else if (state.activeView === "sectors") {
      html = renderSectorsView(filtered);
    } else if (state.activeView === "sources") {
      html = renderSourcesView();
    }

    dom.viewRoot.innerHTML = html;
  }

  function openEventModal(eventId) {
    var ev = null;
    for (var i = 0; i < state.events.length; i++) {
      if (state.events[i].event_id === eventId) {
        ev = state.events[i];
        break;
      }
    }
    if (!ev) return;
    state.selectedEventId = eventId;

    var f = ev.facts || {};
    var cp = ev.company_profile || {};
    var interp = ev.interpretation || {};

    dom.modalBadges.innerHTML =
      (ev.is_demo ? '<span class="mits-pill mits-pill--demo">DEMO RECORD</span>' : "") +
      (ev.symbol
        ? '<span class="mits-pill mits-pill--symbol">' + esc(ev.symbol) + "</span>"
        : ev.bse_code
        ? '<span class="mits-pill mits-pill--symbol">BSE:' + esc(ev.bse_code) + "</span>"
        : "") +
      '<span class="mits-pill ' +
      eng.getPriorityPillClass(ev.priority) +
      '">' +
      esc(ev.priority) +
      " (" +
      esc(ev.priority_score) +
      "/100)</span>" +
      '<span class="mits-pill ' +
      eng.getImpactPillClass(ev.impact_classification) +
      '">' +
      esc(ev.impact_classification) +
      "</span>";

    dom.modalTitle.textContent = ev.headline || "Corporate Event Details";
    dom.modalSubtitle.textContent =
      (ev.company_name || "") +
      " • " +
      (ev.sector || "") +
      " • " +
      (ev.event_category || "") +
      " • Event ID: " +
      ev.event_id;

    var profileStr = cp.industry
      ? cp.industry + " (" + (cp.market_cap_tier || "Tier N/A") + ", " + (cp.listing_exchange || ev.exchange) + ")"
      : "DATA NOT VERIFIED";

    var factsSection =
      '<section class="mits-detail-block mits-detail-block--facts">' +
      '<h3 class="mits-detail-block__title">1. FACTS FROM SOURCE</h3>' +
      '<div class="mits-detail-grid">' +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Company Profile</div><div class="mits-detail-pair__v">' +
      renderValueOrUnverified(profileStr) +
      "</div></div>" +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Source Exchange &amp; Feed</div><div class="mits-detail-pair__v">' +
      esc(ev.exchange) +
      " — " +
      esc(ev.source_name) +
      "</div></div>" +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Event Date / Published (IST)</div><div class="mits-detail-pair__v mits-mono">' +
      esc(ev.event_date) +
      " / " +
      esc(ds.formatIstDateTime(ev.published_at)) +
      "</div></div>" +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Verification Status</div><div class="mits-detail-pair__v mits-mono">' +
      esc(ev.data_verification_status) +
      "</div></div>" +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Deal / Order Value</div><div class="mits-detail-pair__v">' +
      renderValueOrUnverified(
        f.order_value && f.order_value !== "Not Applicable" ? f.order_value : f.deal_value
      ) +
      "</div></div>" +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Relevant Financial Context</div><div class="mits-detail-pair__v">' +
      renderValueOrUnverified(f.revenue_comparison || f.financial_exposure) +
      "</div></div>" +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Equity Dilution / Promoter Δ</div><div class="mits-detail-pair__v">' +
      renderValueOrUnverified(
        f.equity_dilution_pct && f.equity_dilution_pct !== "Not Applicable"
          ? f.equity_dilution_pct
          : f.promoter_holding_change
      ) +
      "</div></div>" +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Original Filing Link</div><div class="mits-detail-pair__v">' +
      renderSourceLink(ev.source_url, ev.source_name, "Open Official Exchange Portal") +
      "</div></div>" +
      "</div>" +
      '<div class="mits-verbatim-box"><strong>Original Announcement Text:</strong><br/>' +
      esc(ev.original_announcement) +
      "</div>" +
      (Array.isArray(f.extracted_points) && f.extracted_points.length
        ? '<div style="margin-top:10px;"><strong style="font-size:12px;">Important Extracted Facts:</strong><ul class="mits-list-clean">' +
          f.extracted_points
            .map(function (pt) {
              return "<li>" + esc(pt) + "</li>";
            })
            .join("") +
          "</ul></div>"
        : "") +
      "</section>";

    var interpSection =
      '<section class="mits-detail-block mits-detail-block--interpretation">' +
      '<h3 class="mits-detail-block__title">2. RULE-BASED INTERPRETATION (NON-ADVISORY)</h3>' +
      '<p style="margin:0 0 10px 0;font-size:12px;color:#94a3b8;"><strong>Methodology:</strong> ' +
      esc(interp.methodology || "MITS Deterministic Rule Engine") +
      "</p>" +
      '<div class="mits-detail-grid">' +
      (Array.isArray(interp.rule_inputs)
        ? interp.rule_inputs
            .map(function (inp) {
              return (
                '<div class="mits-detail-pair"><div class="mits-detail-pair__k">' +
                esc(inp.label) +
                '</div><div class="mits-detail-pair__v">' +
                (inp.status === "UNVERIFIED"
                  ? '<span class="mits-pill mits-pill--unverified">' + esc(inp.value) + "</span>"
                  : esc(inp.value)) +
                "</div></div>"
              );
            })
            .join("")
        : "") +
      "</div>" +
      '<p style="margin:10px 0;font-size:13px;color:#cbd5e1;">' +
      esc(interp.rule_notes || ev.summary) +
      "</p>" +
      '<div class="mits-detail-grid">' +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Potential Positive Factors</div><ul class="mits-list-clean">' +
      (ev.positive_factors || []).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") +
      "</ul></div>" +
      '<div class="mits-detail-pair"><div class="mits-detail-pair__k">Potential Risk Factors</div><ul class="mits-list-clean">' +
      (ev.risk_factors || []).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") +
      "</ul></div>" +
      "</div>" +
      '<div style="margin-top:10px;"><strong style="font-size:12px;">What Investors Should Monitor:</strong><ul class="mits-list-clean">' +
      (interp.what_to_monitor || []).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") +
      "</ul></div>" +
      '<p class="mits-disclaimer-note">Notice: MITS Corporate Intelligence provides rule-based disclosure analysis only and does NOT issue BUY or SELL recommendations.</p>' +
      "</section>";

    var unverifiedList = Array.isArray(ev.unverified_fields) ? ev.unverified_fields : [];
    var unverifiedSection =
      '<section class="mits-detail-block mits-detail-block--unverified">' +
      '<h3 class="mits-detail-block__title">3. DATA NOT VERIFIED</h3>' +
      (unverifiedList.length
        ? '<ul class="mits-list-clean">' +
          unverifiedList
            .map(function (u) {
              return "<li>" + esc(u) + ' — <span class="mits-pill mits-pill--unverified">DATA NOT VERIFIED</span></li>';
            })
            .join("") +
          "</ul>"
        : '<p style="margin:0;font-size:12px;color:#94a3b8;">All core schema fields for this demo record are populated.</p>') +
      "</section>";

    dom.modalBody.innerHTML = factsSection + interpSection + unverifiedSection;
    dom.modalBackdrop.hidden = false;
    document.body.style.overflow = "hidden";
    if (global.location.hash !== "#event/" + eventId) {
      try {
        global.history.replaceState(null, "", "#event/" + encodeURIComponent(eventId));
      } catch (e) {}
    }
  }

  function closeEventModal() {
    dom.modalBackdrop.hidden = true;
    state.selectedEventId = null;
    document.body.style.overflow = "";
    if (global.location.hash && global.location.hash.indexOf("#event/") === 0) {
      try {
        global.history.replaceState(null, "", global.location.pathname + global.location.search);
      } catch (e) {}
    }
  }

  function switchView(viewName) {
    state.activeView = viewName;
    var tabs = document.querySelectorAll("#mits-events-app .mits-nav__tab");
    Array.prototype.forEach.call(tabs, function (btn) {
      if (btn.getAttribute("data-view") === viewName) {
        btn.classList.add("is-active");
      } else {
        btn.classList.remove("is-active");
      }
    });
    render();
  }

  function resetAllFilters() {
    state.filters = {
      search: "",
      date: "ALL",
      category: "ALL",
      sector: "ALL",
      priority: "ALL",
      impact: "ALL",
      exchange: "ALL",
      company: "ALL",
      symbol: ""
    };
    dom.globalSearch.value = "";
    dom.globalDate.value = "ALL";
    dom.globalCategory.value = "ALL";
    render();
  }

  function setLoading(isLoading) {
    dom.loading.hidden = !isLoading;
    dom.error.hidden = true;
    dom.viewRoot.hidden = isLoading;
    if (isLoading) {
      dom.refreshIcon.classList.add("is-spinning");
      dom.refreshText.textContent = "Loading…";
    } else {
      dom.refreshIcon.classList.remove("is-spinning");
      dom.refreshText.textContent = "Refresh";
    }
  }

  function loadData() {
    setLoading(true);
    ds.loadIntelligenceBundle(cfg)
      .then(function (bundle) {
        state.mode = bundle.mode;
        state.manifest = bundle.manifestPayload || null;
        state.summary = bundle.summaryPayload || null;
        state.metadata = bundle.eventsPayload;
        state.events = bundle.eventsPayload.events || [];
        state.sources = (bundle.sourcesPayload && bundle.sourcesPayload.sources) || [];
        populateGlobalSelects();
        setLoading(false);
        render();

        if (global.location.hash && global.location.hash.indexOf("#event/") === 0) {
          var idFromHash = decodeURIComponent(global.location.hash.replace("#event/", ""));
          openEventModal(idFromHash);
        }
      })
      .catch(function (err) {
        setLoading(false);
        dom.viewRoot.hidden = true;
        dom.error.hidden = false;
        dom.statusDot.className = "mits-status-dot mits-status-dot--error";
        dom.statusLabel.textContent = "FEED ERROR";
        dom.errorMsg.textContent =
          (err && err.message ? err.message : "Failed to load corporate intelligence JSON.") +
          " Note: If previewing frontend/index.html directly over file://, serve via `python -m http.server` or use frontend/wordpress/mits-events-embed.html.";
      });
  }

  function bindEvents() {
    document.addEventListener("click", function (e) {
      var tab = e.target.closest("[data-view]");
      if (tab) {
        switchView(tab.getAttribute("data-view"));
        return;
      }

      var navJump = e.target.closest("[data-nav-jump]");
      if (navJump) {
        switchView(navJump.getAttribute("data-nav-jump"));
        return;
      }

      var openBtn = e.target.closest("[data-open-event]");
      if (openBtn) {
        openEventModal(openBtn.getAttribute("data-open-event"));
        return;
      }

      var secBtn = e.target.closest("[data-filter-sector]");
      if (secBtn) {
        state.filters.sector = secBtn.getAttribute("data-filter-sector");
        switchView("events");
        return;
      }

      var actionEl = e.target.closest("[data-action]");
      if (actionEl) {
        var action = actionEl.getAttribute("data-action");
        if (action === "reset-filters") {
          resetAllFilters();
        } else if (action === "toggle-filters") {
          state.mobileFiltersExpanded = !state.mobileFiltersExpanded;
          render();
        }
      }
    });

    dom.viewRoot.addEventListener("change", function (e) {
      var filterKey = e.target.getAttribute("data-filter");
      if (!filterKey) return;
      state.filters[filterKey] = e.target.value;
      if (filterKey === "date") dom.globalDate.value = e.target.value;
      if (filterKey === "category") dom.globalCategory.value = e.target.value;
      render();
    });

    dom.viewRoot.addEventListener("input", function (e) {
      var filterKey = e.target.getAttribute("data-filter");
      if (filterKey === "symbol") {
        state.filters.symbol = e.target.value;
        render();
        var input = document.getElementById("f-symbol");
        if (input) {
          input.focus();
          input.setSelectionRange(input.value.length, input.value.length);
        }
      }
    });

    dom.globalSearch.addEventListener("input", function (e) {
      state.filters.search = e.target.value;
      render();
    });

    dom.globalDate.addEventListener("change", function (e) {
      state.filters.date = e.target.value;
      render();
    });

    dom.globalCategory.addEventListener("change", function (e) {
      state.filters.category = e.target.value;
      render();
    });

    dom.refreshBtn.addEventListener("click", loadData);
    dom.retryBtn.addEventListener("click", loadData);
    dom.modalClose.addEventListener("click", closeEventModal);
    dom.modalBackdrop.addEventListener("click", function (e) {
      if (e.target === dom.modalBackdrop) closeEventModal();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !dom.modalBackdrop.hidden) {
        closeEventModal();
      }
    });
  }

  function init() {
    cacheDom();
    bindEvents();
    loadData();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})(window);
