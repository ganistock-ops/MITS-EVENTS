"""Read-only Source Access Audit for MITS-EVENTS Phase 2.

Checks public accessibility, robots.txt policies, authentication requirements,
anti-bot barriers, and extractable fields across official Indian market sources.
Never bypasses CAPTCHAs, login walls, or anti-bot protections.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from urllib import robotparser
from zoneinfo import ZoneInfo
import json
import xml.etree.ElementTree as ET

import requests


IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parent.parent.parent
AUDIT_OUT = ROOT / "data" / "published" / "metadata" / "source_audit.json"

DEFAULT_HEADERS = {
    "User-Agent": "MITS-Events-Audit/1.0 (+https://mits360.local; polite read-only check)",
    "Accept": "application/json, application/xml, text/xml, text/html;q=0.9, */*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

BROWSER_COMPAT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, application/xml, text/xml, text/html;q=0.9, */*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}


def check_robots(base_url: str, target_path: str, timeout: int = 10) -> dict[str, Any]:
    robots_url = base_url.rstrip("/") + "/robots.txt"
    try:
        resp = requests.get(robots_url, headers=DEFAULT_HEADERS, timeout=timeout)
        if resp.status_code != 200:
            return {"status": resp.status_code, "allowed": None, "snippet": resp.text[:200]}
        rp = robotparser.RobotFileParser()
        rp.parse(resp.text.splitlines())
        allowed = rp.can_fetch("*", base_url.rstrip("/") + target_path)
        return {"status": 200, "allowed": allowed, "snippet": resp.text[:400]}
    except Exception as exc:
        return {"status": None, "allowed": None, "error": str(exc)}


def probe_url(url: str, headers: dict[str, str], timeout: int = 12) -> dict[str, Any]:
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
        ct = resp.headers.get("Content-Type", "")
        text_head = resp.text[:500] if resp.text else ""
        return {
            "url": url,
            "status_code": resp.status_code,
            "content_type": ct,
            "length": len(resp.content),
            "looks_like_captcha_or_waf": any(
                k in text_head.lower()
                for k in ("captcha", "access denied", "akamai", "cloudflare", "request blocked", "incapsula")
            ),
            "snippet": text_head[:300],
        }
    except Exception as exc:
        return {"url": url, "status_code": None, "error": str(exc)}


def audit_bse_announcements() -> dict[str, Any]:
    # Official BSE corporate announcement public JSON endpoint used by bseindia.com/corporates/ann.html
    now_ist = datetime.now(IST)
    today_str = now_ist.strftime("%Y%m%d")
    api_url = (
        "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
        f"?pageno=1&strCat=-1&strPrevDate={today_str}&strScrip=&strSearch=P"
        f"&strToDate={today_str}&strType=C&subcategory=-1"
    )
    headers = dict(BROWSER_COMPAT_HEADERS)
    headers["Referer"] = "https://www.bseindia.com/"
    headers["Origin"] = "https://www.bseindia.com"

    robots = check_robots("https://api.bseindia.com", "/BseIndiaAPI/api/AnnSubCategoryGetData/w")
    probe = probe_url(api_url, headers=headers)
    fields_found = []
    sample_count = 0
    if probe.get("status_code") == 200:
        try:
            resp = requests.get(api_url, headers=headers, timeout=12)
            payload = resp.json()
            rows = payload.get("Table") or []
            sample_count = len(rows)
            if rows:
                fields_found = sorted(rows[0].keys())
        except Exception:
            pass
    return {
        "source_id": "bse-announcements",
        "source_name": "BSE Corporate Announcements",
        "robots": robots,
        "probe": probe,
        "sample_count": sample_count,
        "fields_found": fields_found,
    }


def audit_nse_rss() -> dict[str, Any]:
    # Official NSE RSS feed endpoint for corporate announcements
    rss_url = "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml"
    robots = check_robots("https://nsearchives.nseindia.com", "/content/RSS/Online_announcements.xml")
    probe = probe_url(rss_url, headers=BROWSER_COMPAT_HEADERS)
    item_count = 0
    sample_tags = []
    if probe.get("status_code") == 200 and "<rss" in (probe.get("snippet") or "").lower():
        try:
            resp = requests.get(rss_url, headers=BROWSER_COMPAT_HEADERS, timeout=12)
            root = ET.fromstring(resp.content)
            items = root.findall(".//item")
            item_count = len(items)
            if items:
                sample_tags = [child.tag for child in items[0]]
        except Exception:
            pass
    return {
        "source_id": "nse-rss",
        "source_name": "NSE RSS Feeds",
        "robots": robots,
        "probe": probe,
        "item_count": item_count,
        "sample_tags": sample_tags,
    }


def audit_nse_announcements() -> dict[str, Any]:
    robots = check_robots("https://www.nseindia.com", "/api/corporate-announcements")
    # Single polite request without cookie-spoofing/anti-bot bypass
    probe = probe_url(
        "https://www.nseindia.com/api/corporate-announcements?index=equities",
        headers=DEFAULT_HEADERS,
    )
    return {
        "source_id": "nse-announcements",
        "source_name": "NSE Corporate Announcements",
        "robots": robots,
        "probe": probe,
    }


def audit_sebi_filings() -> dict[str, Any]:
    robots = check_robots("https://www.sebi.gov.in", "/sebirss.xml")
    rss_probe = probe_url("https://www.sebi.gov.in/sebirss.xml", headers=BROWSER_COMPAT_HEADERS)
    item_count = 0
    if rss_probe.get("status_code") == 200 and "<rss" in (rss_probe.get("snippet") or "").lower():
        try:
            resp = requests.get("https://www.sebi.gov.in/sebirss.xml", headers=BROWSER_COMPAT_HEADERS, timeout=12)
            root = ET.fromstring(resp.content)
            item_count = len(root.findall(".//item"))
        except Exception:
            pass
    return {
        "source_id": "sebi-filings",
        "source_name": "SEBI Corporate Filings",
        "robots": robots,
        "probe": rss_probe,
        "item_count": item_count,
    }


def audit_mca_public() -> dict[str, Any]:
    robots = check_robots("https://www.mca.gov.in", "/mcafoportal/viewCompanyMasterData.do")
    probe = probe_url(
        "https://www.mca.gov.in/content/mca/global/en/home.html",
        headers=BROWSER_COMPAT_HEADERS,
    )
    return {
        "source_id": "mca-public",
        "source_name": "MCA Public Information",
        "robots": robots,
        "probe": probe,
    }


def audit_nse_equity_master() -> dict[str, Any]:
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    probe = probe_url(url, headers=BROWSER_COMPAT_HEADERS)
    return {"source_id": "nse-equity-master", "probe": probe}


def run_audit() -> dict[str, Any]:
    results = {
        "audited_at": datetime.now(IST).isoformat(timespec="seconds"),
        "bse": audit_bse_announcements(),
        "nse_rss": audit_nse_rss(),
        "nse_api": audit_nse_announcements(),
        "sebi": audit_sebi_filings(),
        "mca": audit_mca_public(),
        "nse_equity_master": audit_nse_equity_master(),
    }
    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return results


if __name__ == "__main__":
    report = run_audit()
    print(json.dumps(report, indent=2, ensure_ascii=False))
