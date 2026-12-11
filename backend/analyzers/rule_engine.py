"""Transparent Rule-Based Impact & Priority Engine (zero paid AI)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo
import re


IST = ZoneInfo("Asia/Kolkata")

AMOUNT_WITH_UNIT_RE = re.compile(
    r"(?:₹|rs\.?|inr|usd|\$)\s*([\d,]+(?:\.\d+)?)\s*(crore|cr|lakh|lakhs|million|mn|billion|bn)",
    re.IGNORECASE,
)
AMOUNT_NO_UNIT_RE = re.compile(r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\b", re.IGNORECASE)
PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
TIMELINE_RE = re.compile(r"(\d+\s*(?:months?|years?|quarters?|days?))", re.IGNORECASE)


def _extract_amount(text: str) -> tuple[str, float | None]:
    """Extract monetary figure only if explicitly stated; return (display_str, approx_inr_crores_if_known)."""
    m = AMOUNT_WITH_UNIT_RE.search(text)
    if m:
        num_str = m.group(1).replace(",", "")
        unit = m.group(2).lower()
        try:
            val = float(num_str)
        except ValueError:
            val = None
        approx_cr = None
        if val is not None:
            if unit in ("crore", "cr"):
                approx_cr = val
            elif unit in ("lakh", "lakhs"):
                approx_cr = round(val / 100.0, 2)
        return m.group(0).strip(), approx_cr

    m2 = AMOUNT_NO_UNIT_RE.search(text)
    if m2:
        return f"{m2.group(0).strip()} (unit not specified in disclosure text)", None

    return "DATA NOT VERIFIED", None


def _priority_label(score: int) -> str:
    if score >= 75:
        return "HIGH ATTENTION"
    if score >= 55:
        return "IMPORTANT"
    if score >= 35:
        return "MODERATE"
    return "LOW PRIORITY"


class RuleBasedAnalyzer:
    """Applies transparent deterministic scoring rules from config/classification_rules.json."""

    def analyze(self, event: dict[str, Any]) -> dict[str, Any]:
        cat = event["event_category"]
        headline = event.get("headline") or ""
        body = event.get("original_announcement") or ""
        combined = f"{headline} {body}"
        lower = combined.lower()

        amount_str, approx_cr = _extract_amount(combined)
        pct_match = PCT_RE.search(combined)
        pct_val = f"{pct_match.group(1)}%" if pct_match else "DATA NOT VERIFIED"
        tl_match = TIMELINE_RE.search(combined)
        timeline_val = tl_match.group(1) if tl_match else "DATA NOT VERIFIED"

        score = 32
        impact = "INFORMATIONAL"
        methodology = "General Disclosure Analysis v1.0"
        rationale: list[str] = []
        rule_inputs: list[dict[str, str]] = []
        positives: list[str] = []
        risks: list[str] = []
        monitor: list[str] = []
        unverified: list[str] = []

        # Default facts payload
        facts = {
            "deal_value": "DATA NOT VERIFIED",
            "order_value": "DATA NOT VERIFIED",
            "revenue_comparison": "DATA NOT VERIFIED",
            "equity_dilution_pct": "DATA NOT VERIFIED",
            "promoter_holding_change": "DATA NOT VERIFIED",
            "financial_exposure": "DATA NOT VERIFIED",
            "execution_timeline": timeline_val,
            "counterparty": "DATA NOT VERIFIED",
            "extracted_points": [
                f"Source: {event.get('source_name')} ({event.get('exchange')})",
                f"Original disclosure category: {event.get('raw_category') or 'Not specified'} / {event.get('raw_subcategory') or 'General'}",
            ],
        }

        if not event.get("published_time_verified", True):
            unverified.append("Exact intraday exchange publication timestamp (date-level feed)")
        if not event.get("symbol"):
            unverified.append("Verified NSE trading symbol (BSE code or unmapped entity only)")
        if not event.get("sector_verified", False):
            unverified.append("Verified company-to-sector classification")

        # --- A. Order Wins & Contracts ---
        if cat in ("Large Order Wins", "Contract Announcements"):
            methodology = "Order Win & Contract Analysis v1.0"
            is_cancelled = any(k in lower for k in ("cancel", "terminat", "revoked"))
            facts["order_value"] = amount_str
            unverified.append("Verified trailing 12-month revenue baseline for Order-to-Revenue ratio")

            if is_cancelled:
                score = 78
                impact = "NEGATIVE RISK"
                rationale.append("Contract cancellation or termination disclosed.")
                risks.append("Revenue backlog reduction and potential penalty/dispute exposure.")
                monitor.append("Replacement order inflow and contract termination settlement terms.")
            else:
                score = 52
                if approx_cr is not None and approx_cr >= 500:
                    score = 78
                    rationale.append(f"Disclosed order value ({amount_str}) exceeds ₹500 Cr threshold.")
                elif approx_cr is not None and approx_cr >= 100:
                    score = 64
                    rationale.append(f"Disclosed order value ({amount_str}) indicates material contract addition.")
                else:
                    rationale.append("Order/contract disclosed, but verified order-to-revenue materiality is unconfirmed.")

                # Never blindly mark positive if only LoI/MoU or missing value
                if "letter of intent" in lower or "mou" in lower or amount_str == "DATA NOT VERIFIED":
                    impact = "MIXED IMPACT"
                    risks.append("Contract conversion/margin profile and revenue ratio remain DATA NOT VERIFIED.")
                else:
                    impact = "POSITIVE CANDIDATE"
                    positives.append("Adds quantified commercial execution visibility.")
                monitor.append("Execution timeline, margin guidance, and working capital terms.")

            rule_inputs = [
                {"label": "Order Value", "value": amount_str, "status": "UNVERIFIED" if "DATA NOT VERIFIED" in amount_str else "VERIFIED"},
                {"label": "Order-to-Revenue Ratio", "value": "DATA NOT VERIFIED", "status": "UNVERIFIED"},
                {"label": "Execution Timeline", "value": timeline_val, "status": "UNVERIFIED" if timeline_val == "DATA NOT VERIFIED" else "VERIFIED"},
            ]

        # --- B. Fund Raising / Capital Actions ---
        elif cat in ("Fund Raising", "QIP", "Preferential Allotment", "Rights Issue"):
            methodology = "Fund Raising & Dilution Analysis v1.0"
            is_debt = any(k in lower for k in ("ncd", "debenture", "bond", "commercial paper", "debt"))
            facts["deal_value"] = amount_str
            facts["financial_exposure"] = amount_str

            if is_debt:
                score = 48
                impact = "INFORMATIONAL"
                facts["equity_dilution_pct"] = "0% (Debt Instrument)"
                rationale.append("Debt/NCD fundraising event; zero immediate equity dilution.")
            else:
                score = 68 if approx_cr is None or approx_cr < 500 else 78
                impact = "DILUTION CHECK"
                facts["equity_dilution_pct"] = pct_val
                unverified.append("Exact post-issue share count dilution percentage")
                rationale.append("Equity-linked capital raising requires Dilution Check against issue price & use of proceeds.")
                risks.append("Potential equity dilution depending on final issue pricing.")
                positives.append("Capital infusion may strengthen liquidity or fund expansion if deployed productively.")

            rule_inputs = [
                {"label": "Issue Size", "value": amount_str, "status": "UNVERIFIED" if "DATA NOT VERIFIED" in amount_str else "VERIFIED"},
                {"label": "Instrument Type", "value": "Debt" if is_debt else "Equity / Convertible", "status": "VERIFIED"},
                {"label": "Estimated Dilution %", "value": facts["equity_dilution_pct"], "status": "UNVERIFIED" if "DATA NOT VERIFIED" in facts["equity_dilution_pct"] else "VERIFIED"},
            ]
            monitor.append("Final issue price, allocation document, and capital deployment schedule.")

        # --- C. Promoter Transactions & Pledge ---
        elif cat in ("Promoter Transactions", "Pledge Creation or Release"):
            methodology = "Promoter Transaction & Pledge Analysis v1.0"
            facts["promoter_holding_change"] = pct_val
            if "release" in lower:
                score = 62
                impact = "POSITIVE CANDIDATE"
                rationale.append("Promoter share pledge release reduces encumbrance overhang.")
                positives.append("Lower forced-invocation risk on promoter shares.")
            elif "creat" in lower or "invok" in lower:
                score = 76
                impact = "NEGATIVE RISK"
                rationale.append("New pledge creation or invocation increases encumbrance sensitivity.")
                risks.append("Elevated margin-call / pledge overhang on promoter stake.")
            elif "acquir" in lower or "bought" in lower:
                score = 64
                impact = "POSITIVE CANDIDATE"
                rationale.append("Promoter share acquisition disclosed under SAST/PIT rules.")
            elif "sold" in lower or "dispos" in lower:
                score = 66
                impact = "MIXED IMPACT"
                rationale.append("Promoter stake sale disclosed; evaluate sale size vs post-sale holding.")
            else:
                score = 55
                impact = "INFORMATIONAL"
                rationale.append("Promoter shareholding/SAST filing logged.")
            unverified.append("Post-transaction total promoter encumbrance %")
            rule_inputs = [
                {"label": "Shareholding / Pledge %", "value": pct_val, "status": "UNVERIFIED" if pct_val == "DATA NOT VERIFIED" else "VERIFIED"},
            ]
            monitor.append("Updated quarterly shareholding pattern and remaining pledged shares.")

        # --- D. M&A / Strategic Partnership ---
        elif cat in ("Merger", "Demerger", "Acquisition", "Takeover", "Strategic Investment", "Joint Venture"):
            methodology = "M&A & Strategic Transaction Analysis v1.0"
            facts["deal_value"] = amount_str
            score = 62 if cat in ("Strategic Investment", "Joint Venture") else 76
            if approx_cr is not None and approx_cr >= 250:
                score = max(score, 78)
            if "target" in lower and ("revenue" in lower or "targeting" in lower) and amount_str != "DATA NOT VERIFIED":
                # Aspirational revenue target (e.g. targeting Rs. X annual revenue) is NOT deal consideration
                facts["deal_value"] = "DATA NOT VERIFIED (Aspirational revenue target mentioned)"
                unverified.append("Confirmed transaction capital commitment / deal consideration")
                score = min(score, 62)

            impact = "MIXED IMPACT" if "DATA NOT VERIFIED" in facts["deal_value"] else "POSITIVE CANDIDATE"
            rationale.append(f"Corporate restructuring / strategic transaction classified under {cat}.")
            if "DATA NOT VERIFIED" in facts["deal_value"]:
                risks.append("Binding consideration, margin contribution, and timeline require full PDF verification.")
            rule_inputs = [
                {"label": "Deal Consideration", "value": facts["deal_value"], "status": "UNVERIFIED" if "DATA NOT VERIFIED" in facts["deal_value"] else "VERIFIED"},
                {"label": "Ownership %", "value": pct_val, "status": "UNVERIFIED" if pct_val == "DATA NOT VERIFIED" else "VERIFIED"},
            ]
            monitor.append("Definitive agreement conditions, regulatory approvals, and financial closure.")

        # --- E. Governance & Regulatory ---
        elif cat in (
            "Auditor Resignation or Appointment",
            "Management Changes",
            "Regulatory Developments",
            "Court and Legal Developments",
            "Corporate Governance",
            "Material Litigation",
            "Insolvency and Resolution",
        ):
            methodology = "Governance & Regulatory Analysis v1.0"
            facts["financial_exposure"] = amount_str
            is_adverse = any(
                k in lower
                for k in (
                    "resign",
                    "penalty",
                    "defaulter",
                    "recovery",
                    "adjudication",
                    "usfda",
                    "form 483",
                    "show cause",
                    "insolvency",
                    "demand",
                    "litigation",
                )
            )
            if cat == "Auditor Resignation or Appointment" and "resign" in lower:
                score = 88
                impact = "GOVERNANCE ALERT"
                rationale.append("Mid-tenure or pre-expiry statutory auditor exit triggers Governance Alert.")
                risks.append("Audit transition and internal control scrutiny pending Annexure-A review.")
            elif cat == "Insolvency and Resolution" or "recovery" in lower or "defaulter" in lower or "penalty" in lower:
                score = 78 if "sebi" in lower or "insolvency" in lower else 68
                impact = "NEGATIVE RISK" if is_adverse else "INFORMATIONAL"
                rationale.append("Adverse regulatory/enforcement or legal action disclosed.")
                risks.append("Potential monetary liability, compliance overhang, or legal uncertainty.")
            elif cat == "Management Changes":
                if "resign" in lower or "cessation" in lower:
                    score = 64
                    impact = "GOVERNANCE ALERT"
                    rationale.append("Key executive / director resignation requires continuity assessment.")
                else:
                    score = 46
                    impact = "INFORMATIONAL"
                    rationale.append("Board or leadership appointment / strengthening disclosed.")
                    positives.append("Board/leadership addition disclosed under Reg 30.")
            else:
                score = 54 if is_adverse else 42
                impact = "NEGATIVE RISK" if is_adverse else "INFORMATIONAL"
                rationale.append(f"Governance/regulatory disclosure logged under {cat}.")

            rule_inputs = [
                {"label": "Financial Exposure", "value": amount_str, "status": "UNVERIFIED" if "DATA NOT VERIFIED" in amount_str else "VERIFIED"},
                {"label": "Regulatory / Legal Signal", "value": impact, "status": "VERIFIED"},
            ]
            monitor.append("Full exchange PDF attachment, statutory annexures, and management response.")

        # --- F. Shareholder Actions ---
        elif cat in ("Buyback", "Bonus Issue", "Stock Split", "Dividend"):
            methodology = "Shareholder Action Rule Set v1.0"
            score = 68 if cat == "Buyback" else 48
            impact = "SHAREHOLDER EVENT"
            facts["deal_value"] = amount_str if cat == "Buyback" else "Not Applicable"
            rationale.append(f"Direct shareholder corporate action ({cat}) disclosed.")
            positives.append("Direct shareholder entitlement or capital return action.")
            rule_inputs = [
                {"label": "Action Type", "value": cat, "status": "VERIFIED"},
                {"label": "Value / Ratio", "value": amount_str, "status": "UNVERIFIED" if "DATA NOT VERIFIED" in amount_str else "VERIFIED"},
            ]
            monitor.append("Record date, ex-date, and formal entitlement notice.")

        # --- G. Credit Rating & Financial Results & Other ---
        elif cat == "Credit Rating Changes":
            methodology = "Credit & Rating Rule Set v1.0"
            if "upgrade" in lower or "positive" in lower:
                score = 60
                impact = "POSITIVE CANDIDATE"
                rationale.append("Credit rating upgrade or positive outlook revision.")
            elif "downgrade" in lower or "negative" in lower or "watch" in lower:
                score = 72
                impact = "NEGATIVE RISK"
                rationale.append("Credit rating downgrade or negative outlook/watch.")
            else:
                score = 44
                impact = "INFORMATIONAL"
                rationale.append("Credit rating reaffirmation disclosed.")
            rule_inputs = [{"label": "Rating Context", "value": impact, "status": "VERIFIED"}]
            monitor.append("Full rating rationale PDF covering debt quantum and liquidity.")

        else:
            # Other Important Announcements / Major Business Developments / Results
            methodology = "General Materiality Screen v1.0"
            score = 42 if cat == "Major Business Developments" else 28
            impact = "INFORMATIONAL"
            rationale.append(
                "Routine or non-quantified corporate disclosure retained for completeness."
                if not event.get("needs_review")
                else "Flagged OTHER / NEEDS REVIEW because disclosure did not match specialized rule patterns."
            )
            rule_inputs = [
                {"label": "Classification Confidence", "value": event.get("classification_confidence", "NEEDS_REVIEW"), "status": "VERIFIED"},
            ]
            monitor.append("Verify attached filing PDF if further operational details are required.")

        priority = _priority_label(score)
        now_ist = datetime.now(IST).isoformat(timespec="seconds")

        if not positives:
            positives.append("Formal exchange/regulator transparency preserved with direct source link.")
        if not risks:
            risks.append("Full quantitative context should be verified directly in the attached source PDF.")
        if not monitor:
            monitor.append("Follow-up Reg 30 filings and attached PDF annexures.")

        verification_status = (
            "VERIFIED_EXCHANGE_FILING"
            if (event.get("symbol") and event.get("published_time_verified", True))
            else "PARTIAL_DATA_NOT_VERIFIED"
        )

        # Preserve deduplicated output schema matching frontend Phase 1 contract
        enriched = {
            "event_id": event["event_id"],
            "is_demo": False,
            "company_name": event["company_name"],
            "symbol": event.get("symbol"),
            "bse_code": event.get("bse_code"),
            "isin": event.get("isin"),
            "mapping_status": event.get("mapping_status", "UNMAPPED"),
            "exchange": event["exchange"],
            "sector": event["sector"],
            "company_profile": {
                "industry": event.get("raw_category") or "DATA NOT VERIFIED",
                "market_cap_tier": "DATA NOT VERIFIED",
                "listing_exchange": event["exchange"],
            },
            "headline": headline,
            "original_announcement": body,
            "summary": f"{event['company_name']} — {cat} disclosure collected from {event['source_name']}.",
            "event_category": cat,
            "classification_confidence": event.get("classification_confidence"),
            "needs_review": bool(event.get("needs_review", False)),
            "priority": priority,
            "priority_score": score,
            "impact_classification": impact,
            "event_date": event["event_date"],
            "published_at": event["published_at"],
            "collected_at": event.get("collected_at") or now_ist,
            "source_name": event["source_name"],
            "source_url": event["source_url"],
            "alternate_sources": event.get("alternate_sources", []),
            "facts": facts,
            "high_priority_rationale": rationale,
            "interpretation": {
                "methodology": methodology,
                "rule_inputs": rule_inputs,
                "rule_notes": " ".join(rationale),
                "what_to_monitor": monitor,
            },
            "positive_factors": positives,
            "risk_factors": risks,
            "unverified_fields": sorted(set(unverified)),
            "data_verification_status": verification_status,
            "duplicate_group_id": event["duplicate_group_id"],
            "last_updated": now_ist,
        }
        return enriched
