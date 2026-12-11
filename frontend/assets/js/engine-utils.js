/**
 * MITS CORPORATE INTELLIGENCE — Deterministic UI Analytics & Filtering Utilities
 */
(function (global) {
  "use strict";

  var PRIORITY_CLASS_MAP = {
    "HIGH ATTENTION": "mits-pill--high-attention",
    "IMPORTANT": "mits-pill--important",
    "MODERATE": "mits-pill--moderate",
    "LOW PRIORITY": "mits-pill--low-priority"
  };

  var IMPACT_CLASS_MAP = {
    "POSITIVE CANDIDATE": "mits-pill--positive",
    "NEGATIVE RISK": "mits-pill--negative",
    "GOVERNANCE ALERT": "mits-pill--governance",
    "DILUTION CHECK": "mits-pill--dilution",
    "MIXED IMPACT": "mits-pill--mixed",
    "SHAREHOLDER EVENT": "mits-pill--shareholder",
    "INFORMATIONAL": "mits-pill--info"
  };

  var SOURCE_STATUS_CLASS_MAP = {
    "CONNECTED": "mits-pill--connected",
    "NOT CHECKED": "mits-pill--not-checked",
    "TEMPORARILY UNAVAILABLE": "mits-pill--unavailable",
    "ACCESS RESTRICTED": "mits-pill--unavailable",
    "ERROR": "mits-pill--error"
  };

  function getPriorityPillClass(priority) {
    return PRIORITY_CLASS_MAP[priority] || "mits-pill--low-priority";
  }

  function getImpactPillClass(impact) {
    return IMPACT_CLASS_MAP[impact] || "mits-pill--info";
  }

  function getSourceStatusPillClass(status) {
    return SOURCE_STATUS_CLASS_MAP[status] || "mits-pill--not-checked";
  }

  function getUniqueDates(events) {
    var set = {};
    events.forEach(function (ev) {
      if (ev.event_date) set[ev.event_date] = true;
    });
    return Object.keys(set).sort().reverse();
  }

  function filterEvents(events, filters) {
    var search = (filters.search || "").trim().toLowerCase();
    return events.filter(function (ev) {
      if (filters.date && filters.date !== "ALL" && ev.event_date !== filters.date) {
        return false;
      }
      if (filters.category && filters.category !== "ALL" && ev.event_category !== filters.category) {
        return false;
      }
      if (filters.sector && filters.sector !== "ALL" && ev.sector !== filters.sector) {
        return false;
      }
      if (filters.priority && filters.priority !== "ALL" && ev.priority !== filters.priority) {
        return false;
      }
      if (filters.impact && filters.impact !== "ALL" && ev.impact_classification !== filters.impact) {
        return false;
      }
      if (filters.exchange && filters.exchange !== "ALL" && ev.exchange !== filters.exchange) {
        return false;
      }
      if (filters.company && filters.company !== "ALL") {
        var cmp = filters.company.toLowerCase();
        var nameMatch = (ev.company_name || "").toLowerCase().indexOf(cmp) !== -1;
        if (!nameMatch) return false;
      }
      if (filters.symbol && filters.symbol.trim() !== "") {
        var symQuery = filters.symbol.trim().toLowerCase();
        var sym = (ev.symbol || "").toLowerCase();
        if (sym.indexOf(symQuery) === -1) return false;
      }
      if (search) {
        var haystack = [
          ev.company_name,
          ev.symbol,
          ev.sector,
          ev.event_category,
          ev.headline,
          ev.summary,
          ev.impact_classification
        ]
          .join(" ")
          .toLowerCase();
        if (haystack.indexOf(search) === -1) return false;
      }
      return true;
    });
  }

  function computeDashboardMetrics(displayedEvents, referenceDate) {
    var targetDate = referenceDate;
    if (!targetDate && displayedEvents.length > 0) {
      var dates = getUniqueDates(displayedEvents);
      targetDate = dates[0];
    }

    var todayEvents = targetDate
      ? displayedEvents.filter(function (ev) { return ev.event_date === targetDate; })
      : displayedEvents;

    var highImpact = displayedEvents.filter(function (ev) {
      return ev.priority === "HIGH ATTENTION";
    }).length;

    var positiveCandidates = displayedEvents.filter(function (ev) {
      return ev.impact_classification === "POSITIVE CANDIDATE";
    }).length;

    var riskAlerts = displayedEvents.filter(function (ev) {
      return (
        ev.impact_classification === "NEGATIVE RISK" ||
        ev.impact_classification === "GOVERNANCE ALERT" ||
        ev.impact_classification === "DILUTION CHECK"
      );
    }).length;

    var shareholderEvents = displayedEvents.filter(function (ev) {
      return ev.impact_classification === "SHAREHOLDER EVENT";
    }).length;

    var activeSectors = {};
    displayedEvents.forEach(function (ev) {
      if (ev.sector) activeSectors[ev.sector] = true;
    });

    return {
      referenceDate: targetDate,
      totalEventsToday: todayEvents.length,
      totalInView: displayedEvents.length,
      highImpactCount: highImpact,
      positiveCandidatesCount: positiveCandidates,
      riskAlertsCount: riskAlerts,
      shareholderEventsCount: shareholderEvents,
      activeSectorsCount: Object.keys(activeSectors).length
    };
  }

  function computeSectorIntelligence(events, sectorMasterList) {
    var map = {};
    sectorMasterList.forEach(function (sec) {
      map[sec] = {
        sector: sec,
        totalEvents: 0,
        highPriorityEvents: 0,
        companies: {},
        developments: []
      };
    });

    events.forEach(function (ev) {
      var sec = map[ev.sector] ? ev.sector : "Others";
      var bucket = map[sec];
      bucket.totalEvents += 1;
      if (ev.priority === "HIGH ATTENTION" || ev.priority === "IMPORTANT") {
        bucket.highPriorityEvents += 1;
      }
      var compLabel = ev.symbol ? ev.symbol : ev.company_name;
      if (compLabel) {
        bucket.companies[compLabel] = (bucket.companies[compLabel] || 0) + 1;
      }
      bucket.developments.push({
        event_id: ev.event_id,
        symbol: ev.symbol || ev.company_name,
        category: ev.event_category,
        priority: ev.priority,
        score: ev.priority_score
      });
    });

    return Object.keys(map)
      .map(function (sec) {
        var b = map[sec];
        b.developments.sort(function (a, bDev) {
          return (bDev.score || 0) - (a.score || 0);
        });
        return {
          sector: b.sector,
          totalEvents: b.totalEvents,
          highPriorityEvents: b.highPriorityEvents,
          relevantCompanies: Object.keys(b.companies).slice(0, 5),
          majorDevelopments: b.developments.slice(0, 3)
        };
      })
      .sort(function (a, b) {
        if (b.totalEvents !== a.totalEvents) return b.totalEvents - a.totalEvents;
        return b.highPriorityEvents - a.highPriorityEvents;
      });
  }

  function getLatestPublishedTimestamp(events) {
    var latest = null;
    events.forEach(function (ev) {
      if (!ev.published_at) return;
      var t = new Date(ev.published_at).getTime();
      if (!isNaN(t) && (!latest || t > latest.ts)) {
        latest = { ts: t, iso: ev.published_at };
      }
    });
    return latest ? latest.iso : null;
  }

  global.MITSEngineUtils = {
    getPriorityPillClass: getPriorityPillClass,
    getImpactPillClass: getImpactPillClass,
    getSourceStatusPillClass: getSourceStatusPillClass,
    getUniqueDates: getUniqueDates,
    filterEvents: filterEvents,
    computeDashboardMetrics: computeDashboardMetrics,
    computeSectorIntelligence: computeSectorIntelligence,
    getLatestPublishedTimestamp: getLatestPublishedTimestamp
  };
})(window);
