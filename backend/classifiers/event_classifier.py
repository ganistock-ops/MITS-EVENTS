"""Deterministic Event Category Classifier using config/event_categories.json."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import re


ROOT = Path(__file__).resolve().parent.parent.parent
CATEGORIES_PATH = ROOT / "config" / "event_categories.json"


@dataclass
class ClassificationResult:
    event_category: str
    confidence: str  # "HIGH" | "MEDIUM" | "NEEDS_REVIEW"
    needs_review: bool
    matched_rule: str


# Ordered specificity rules (more specific categories first to avoid generic shadowing)
CATEGORY_PATTERNS: list[tuple[str, list[str], list[str]]] = [
    # (category_name, positive_regexes, exclusion_regexes)
    (
        "Auditor Resignation or Appointment",
        [r"\b(?:statutory|joint)\s+auditor\b", r"\bauditor\s+(?:resign|appoint|change|cessation)\b"],
        [r"\binternal\s+auditor\b"],
    ),
    (
        "Pledge Creation or Release",
        [r"\bpledge\b.*\b(?:creat|releas|invok|encumbrance)\b", r"\bsast\s+reg(?:ulation)?\s*31\b", r"\bdisclosure\s+of\s+encumbered\s+shares\b"],
        [],
    ),
    (
        "Promoter Transactions",
        [r"\bpromoter\b.*\b(?:acquir|dispos|sold|bought|inter-se|sast\s+reg|pit\s+reg|trading\s+plan)\b", r"\bsast\s+regulation\s+29\b", r"\bregulation\s+7\(2\).*insider\b"],
        [],
    ),
    (
        "Insolvency and Resolution",
        [r"\bcirp\b", r"\bibc\b", r"\binsolvency\b", r"\bnclt\b.*\b(?:resolution\s+plan|liquidation|moratorium)\b"],
        [],
    ),
    (
        "Demerger",
        [r"\bdemerger\b", r"\bhiving\s+off\b"],
        [r"\bdeni(?:al|ed)\b", r"\bno\s+proposal\b"],
    ),
    (
        "Merger",
        [r"\bamalgamation\b", r"\bscheme\s+of\s+merger\b", r"\bmerger\s+of\b"],
        [r"\bdeni(?:al|ed)\b", r"\bno\s+proposal\b", r"\bdemerger\b"],
    ),
    (
        "Takeover",
        [r"\bopen\s+offer\b", r"\btakeover\b", r"\bsubstantial\s+acquisition\s+of\s+shares\b"],
        [r"\bdeni(?:al|ed)\b"],
    ),
    (
        "Acquisition",
        [r"\bacquisition\s+of\b", r"\bto\s+acquire\b", r"\bshare\s+purchase\s+agreement\b", r"\bacquired\s+\d+"],
        [r"\bdeni(?:al|ed)\b", r"\bno\s+acquisition\b", r"\brumour\s+clarification\b"],
    ),
    (
        "Joint Venture",
        [r"\bjoint\s+venture\b", r"\bjv\s+agreement\b", r"\bjoint\s+development\s+agreement\b"],
        [],
    ),
    (
        "Strategic Investment",
        [r"\bstrategic\s+(?:investment|partnership|alliance)\b", r"\bpartner(?:ship|ing)\s+with\b"],
        [],
    ),
    (
        "QIP",
        [r"\bqip\b", r"\bqualified\s+institutions\s+placement\b"],
        [],
    ),
    (
        "Preferential Allotment",
        [r"\bpreferential\s+(?:allotment|issue)\b", r"\bwarrants?\s+on\s+preferential\b"],
        [],
    ),
    (
        "Rights Issue",
        [r"\brights\s+issue\b", r"\brights\s+entitlement\b"],
        [],
    ),
    (
        "Fund Raising",
        [r"\bfund\s*rais(?:ing|e)\b", r"\brais(?:ing|e)\s+of\s+funds\b", r"\bncd\b.*\bissue\b", r"\bdebentures?\b.*\ballotment\b"],
        [r"\bredemption\s+of\s+commercial\s+paper\b"],
    ),
    (
        "Buyback",
        [r"\bbuy\s*-?\s*back\b", r"\btender\s+offer\b.*\bequity\s+shares\b"],
        [],
    ),
    (
        "Bonus Issue",
        [r"\bbonus\s+(?:issue|shares)\b"],
        [],
    ),
    (
        "Stock Split",
        [r"\bstock\s+split\b", r"\bsub-?division\s+of\s+(?:equity\s+)?shares\b"],
        [],
    ),
    (
        "Dividend",
        [r"\b(?:interim|final|special)\s+dividend\b", r"\bdividend\b.*\bper\s+(?:equity\s+)?share\b"],
        [r"\bno\s+dividend\b", r"\bnot\s+recommend(?:ed)?\s+any\s+dividend\b"],
    ),
    (
        "Large Order Wins",
        [r"\b(?:mega|large|major)\s+order\b", r"\border\s+(?:win|award|bagged|received)\b", r"\bletter\s+of\s+(?:award|intent)\b.*\b(?:rs|inr|crore|cr|usd)\b"],
        [r"\border\s+cancel(?:led|lation)\b"],
    ),
    (
        "Contract Announcements",
        [r"\bcontract\s+(?:award|won|bagged|signed|agreement|cancel)\b", r"\bwork\s+order\b", r"\bsupply\s+agreement\b"],
        [],
    ),
    (
        "Credit Rating Changes",
        [r"\bcredit\s+rating\b", r"\bcrisil\b", r"\bicra\b", r"\bcare\s+ratings\b", r"\bindia\s+ratings\b", r"\bbrickwork\b"],
        [],
    ),
    (
        "Material Financial Results",
        [r"\b(?:unaudited|audited)\s+financial\s+results\b", r"\bquarterly\s+results\b", r"\bfinancial\s+results\s+for\s+the\b"],
        [r"\bnotice\s+of\s+board\s+meeting\b"],
    ),
    (
        "Regulatory Developments",
        [
            r"\busfda\b",
            r"\bsebi\b.*\b(?:order|adjudication|recovery|settlement|show\s+cause|direction)\b",
            r"\b(?:recovery\s+certificate|notice\s+of\s+demand|attachment\s+of\s+bank|release\s+order|prohibitory\s+order)\b",
            r"\brbi\b.*\b(?:penalty|directive|approval)\b",
            r"\bregulatory\b.*\b(?:action|approval|clearance)\b",
            r"\bpenalty\b.*\bimposed\b",
        ],
        [],
    ),
    (
        "Material Litigation",
        [r"\blitigation\b", r"\barbitration\b", r"\btax\s+demand\b", r"\bgst\s+demand\b", r"\bshow\s+cause\s+notice\b"],
        [],
    ),
    (
        "Court and Legal Developments",
        [r"\bhigh\s+court\b", r"\bsupreme\s+court\b", r"\btribunal\b", r"\bappeal\s+no\.?\b", r"\blegal\s+proceedings\b"],
        [],
    ),
    (
        "Management Changes",
        [r"\b(?:ceo|cfo|md|managing\s+director|whole-?time\s+director|company\s+secretary|key\s+managerial\s+personnel|kmp|director)\b.*\b(?:appoint|resign|cessation|retire|change)\b", r"\bstrengthen(?:s|ing)?\s+board\b"],
        [],
    ),
    (
        "Corporate Governance",
        [r"\bcorporate\s+governance\b", r"\bpostal\s+ballot\b", r"\be-?voting\b", r"\brelated\s+party\s+transaction\b", r"\bclarification\b.*\b(?:news|rumour)\b"],
        [],
    ),
    (
        "Major Business Developments",
        [r"\bcommencement\s+of\s+(?:commercial\s+)?production\b", r"\bplant\s+commissioning\b", r"\bcapacity\s+expansion\b", r"\bpress\s+release\b", r"\bmedia\s+release\b"],
        [],
    ),
]


class EventClassifier:
    """Deterministic keyword + contradiction-checked classifier."""

    def __init__(self, categories_path: Path | None = None) -> None:
        self.categories_path = categories_path or CATEGORIES_PATH
        cfg = json.loads(self.categories_path.read_text(encoding="utf-8"))
        self.valid_categories = {c["name"] for c in cfg["categories"]}

    def classify(self, normalized: dict) -> ClassificationResult:
        headline = normalized.get("headline") or ""
        body = normalized.get("original_announcement") or ""
        raw_cat = normalized.get("raw_category") or ""
        raw_sub = normalized.get("raw_subcategory") or ""
        combined = f"{headline} {body} {raw_cat} {raw_sub}".lower()

        # Check contradiction / denial patterns before applying positive match
        is_denial_or_clarification = bool(
            re.search(r"\b(?:clarification\s+on\s+news|deni(?:es|ed)\s+the\s+rumour|no\s+such\s+proposal)\b", combined)
        )

        for category, pos_patterns, exc_patterns in CATEGORY_PATTERNS:
            if category not in self.valid_categories:
                continue
            if any(re.search(exc, combined, re.IGNORECASE) for exc in exc_patterns):
                continue
            if is_denial_or_clarification and category in {"Acquisition", "Merger", "Demerger", "Takeover"}:
                continue
            for pat in pos_patterns:
                if re.search(pat, combined, re.IGNORECASE):
                    conf = "HIGH" if re.search(pat, body.lower() or headline.lower(), re.IGNORECASE) else "MEDIUM"
                    return ClassificationResult(
                        event_category=category,
                        confidence=conf,
                        needs_review=False,
                        matched_rule=f"{category}: matched pattern `{pat}`",
                    )

        return ClassificationResult(
            event_category="Other Important Announcements",
            confidence="NEEDS_REVIEW",
            needs_review=True,
            matched_rule="OTHER / NEEDS REVIEW: no deterministic category rule matched",
        )
