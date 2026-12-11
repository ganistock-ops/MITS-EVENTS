"""Cross-exchange Duplicate Detection & Stable Event ID Assignment."""

from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any
import hashlib
import re

from .company_mapper import normalize_company_key


QUOTED_PHRASE_RE = re.compile(r'["\']([^"\']{12,})["\']')
STOPWORDS = {"limited", "ltd", "has", "informed", "the", "exchange", "regarding", "press", "release", "titled", "under", "regulation", "lodr", "stock", "announcement"}


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    return {w for w in words if w not in STOPWORDS}


def _same_company(a: dict[str, Any], b: dict[str, Any]) -> bool:
    if a.get("mapping_status") == "UNMAPPED" or b.get("mapping_status") == "UNMAPPED":
        return False
    if a.get("symbol") and b.get("symbol") and a["symbol"] == b["symbol"]:
        return True
    if a.get("bse_code") and b.get("bse_code") and a["bse_code"] == b["bse_code"]:
        return True
    na = normalize_company_key(a.get("company_name"))
    nb = normalize_company_key(b.get("company_name"))
    return bool(na and nb and na == nb and na != "unmapped entity")


def _announcements_match(a: dict[str, Any], b: dict[str, Any]) -> bool:
    if a.get("raw_key") and b.get("raw_key") and a["raw_key"] == b["raw_key"]:
        return True

    if not _same_company(a, b):
        return False

    if a.get("event_date") != b.get("event_date"):
        return False

    # Same exchange + different source document/URL should NOT merge unless text is virtually identical
    if a.get("exchange") == b.get("exchange") and (
        (a.get("source_doc_id") and b.get("source_doc_id") and a["source_doc_id"] != b["source_doc_id"])
        or (a.get("source_url") != b.get("source_url"))
    ):
        text_a = (a.get("headline") or "") + " " + (a.get("original_announcement") or "")
        text_b = (b.get("headline") or "") + " " + (b.get("original_announcement") or "")
        return SequenceMatcher(None, text_a.lower(), text_b.lower()).ratio() >= 0.94

    # Check shared quoted release title (common across NSE & BSE Reg 30 press releases)
    text_a = (a.get("headline") or "") + " " + (a.get("original_announcement") or "")
    text_b = (b.get("headline") or "") + " " + (b.get("original_announcement") or "")
    quotes_a = {q.lower().strip() for q in QUOTED_PHRASE_RE.findall(text_a)}
    quotes_b = {q.lower().strip() for q in QUOTED_PHRASE_RE.findall(text_b)}
    if quotes_a and quotes_b and quotes_a.intersection(quotes_b):
        return True

    # Token Jaccard + SequenceMatcher check on headline + original announcement
    tok_a = _tokens(text_a)
    tok_b = _tokens(text_b)
    jaccard = len(tok_a & tok_b) / len(tok_a | tok_b) if (tok_a and tok_b) else 0.0
    seq = SequenceMatcher(None, (a.get("headline") or "").lower(), (b.get("headline") or "").lower()).ratio()
    return jaccard >= 0.45 or seq >= 0.72


def make_stable_ids(record: dict[str, Any]) -> tuple[str, str]:
    date_part = (record.get("event_date") or "0000-00-00").replace("-", "")
    ident = record.get("symbol") or record.get("bse_code") or "UNMAP"
    norm_co = normalize_company_key(record.get("company_name"))
    # Anchor hash to company + date + core tokens so repeated runs & cross-exchange merges stay deterministic
    core_tokens = " ".join(sorted(_tokens(record.get("headline") or "")))[:120]
    digest = hashlib.sha256(f"{norm_co}|{date_part}|{core_tokens}".encode("utf-8")).hexdigest()[:8].upper()
    return f"MITS-EVT-{date_part}-{ident}-{digest}", f"DUP-{date_part}-{digest}"


def deduplicate_events(normalized_records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Group and merge duplicate announcements across sources; return (unique_records, duplicates_merged_count)."""
    groups: list[list[dict[str, Any]]] = []
    for rec in normalized_records:
        placed = False
        for grp in groups:
            if _announcements_match(grp[0], rec):
                grp.append(rec)
                placed = True
                break
        if not placed:
            groups.append([rec])

    merged_results: list[dict[str, Any]] = []
    duplicates_merged = 0

    for grp in groups:
        # Prefer verified NSE symbol record or richer BSE record as canonical base
        grp_sorted = sorted(
            grp,
            key=lambda r: (
                1 if r.get("symbol") else 0,
                1 if r.get("exchange") == "BSE" else 0,
                len(r.get("original_announcement") or ""),
            ),
            reverse=True,
        )
        primary = dict(grp_sorted[0])
        if len(grp_sorted) > 1:
            duplicates_merged += len(grp_sorted) - 1

        exchanges = sorted({r.get("exchange") for r in grp_sorted if r.get("exchange")})
        if exchanges == ["BSE", "NSE"]:
            primary["exchange"] = "NSE & BSE"
        else:
            primary["exchange"] = " & ".join(exchanges)

        # Merge verified identifiers across duplicate copies (e.g., NSE symbol + BSE code)
        for copy in grp_sorted:
            if not primary.get("symbol") and copy.get("symbol"):
                primary["symbol"] = copy["symbol"]
            if not primary.get("bse_code") and copy.get("bse_code"):
                primary["bse_code"] = copy["bse_code"]
            if not primary.get("isin") and copy.get("isin"):
                primary["isin"] = copy["isin"]
            if primary.get("mapping_status") == "UNMAPPED" and copy.get("mapping_status") != "UNMAPPED":
                primary["mapping_status"] = copy["mapping_status"]

        alternate_sources = []
        seen_urls = set()
        for copy in grp_sorted:
            url = copy.get("source_url")
            if url and url not in seen_urls:
                seen_urls.add(url)
                alternate_sources.append(
                    {
                        "exchange": copy.get("exchange"),
                        "source_name": copy.get("source_name"),
                        "source_url": url,
                        "published_at": copy.get("published_at"),
                    }
                )
        primary["alternate_sources"] = alternate_sources

        event_id, dup_group_id = make_stable_ids(primary)
        primary["event_id"] = event_id
        primary["duplicate_group_id"] = dup_group_id
        merged_results.append(primary)

    return merged_results, duplicates_merged
