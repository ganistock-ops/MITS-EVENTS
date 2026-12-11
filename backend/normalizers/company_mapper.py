"""Official Company, NSE Symbol, BSE Code, and Sector Mapping (zero-guessing)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import csv
import json
import re


ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_NSE_MASTER = ROOT / "data" / "raw" / "nse" / "equity_master.csv"
SECTOR_OVERRIDES_PATH = ROOT / "config" / "company_sectors.json"

SUFFIX_RE = re.compile(
    r"\b(limited|ltd|private|pvt|india|the|corp|corporation|co)\b",
    re.IGNORECASE,
)


def normalize_company_key(name: str | None) -> str:
    if not name:
        return ""
    cleaned = re.sub(r"[^a-zA-Z0-9\s&]", " ", name.lower())
    cleaned = cleaned.replace("&", " and ")
    cleaned = SUFFIX_RE.sub(" ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


@dataclass
class MappedCompany:
    company_name: str
    symbol: str | None
    bse_code: str | None
    isin: str | None
    sector: str
    mapping_status: str  # "VERIFIED_NSE_MASTER" | "BSE_SCRIP_ONLY" | "UNMAPPED"
    sector_verified: bool


class CompanyMapper:
    """Maps raw company names/codes using official EQUITY_L.csv without guessing."""

    def __init__(
        self,
        nse_master_path: Path | None = None,
        sector_map_path: Path | None = None,
    ) -> None:
        self.nse_master_path = nse_master_path or DEFAULT_NSE_MASTER
        self.sector_map_path = sector_map_path or SECTOR_OVERRIDES_PATH
        self.by_symbol: dict[str, dict[str, str]] = {}
        self.by_norm_name: dict[str, dict[str, str]] = {}
        self.sector_by_symbol: dict[str, str] = {}
        self.sector_by_norm_name: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if self.nse_master_path.exists():
            with self.nse_master_path.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for raw_row in reader:
                    row = {k.strip(): (v or "").strip() for k, v in raw_row.items() if k}
                    sym = row.get("SYMBOL", "").upper()
                    cname = row.get("NAME OF COMPANY", "")
                    isin = row.get("ISIN NUMBER") or None
                    if not sym or not cname:
                        continue
                    entry = {"symbol": sym, "company_name": cname, "isin": isin}
                    self.by_symbol[sym] = entry
                    norm = normalize_company_key(cname)
                    if norm and norm not in self.by_norm_name:
                        self.by_norm_name[norm] = entry

        if self.sector_map_path.exists():
            try:
                data = json.loads(self.sector_map_path.read_text(encoding="utf-8"))
                for sym, sec in (data.get("by_symbol") or {}).items():
                    self.sector_by_symbol[sym.upper()] = sec
                for cname, sec in (data.get("by_company") or {}).items():
                    self.sector_by_norm_name[normalize_company_key(cname)] = sec
            except Exception:
                pass

    def resolve(
        self,
        company_name: str | None,
        symbol_hint: str | None = None,
        bse_code: str | None = None,
    ) -> MappedCompany:
        raw_name = (company_name or "").strip()
        sym_clean = (symbol_hint or "").strip().upper() or None
        bse_clean = str(bse_code).strip() if bse_code not in (None, "") else None

        matched = None
        if sym_clean and sym_clean in self.by_symbol:
            matched = self.by_symbol[sym_clean]
        elif raw_name:
            norm = normalize_company_key(raw_name)
            if norm in self.by_norm_name:
                matched = self.by_norm_name[norm]

        if matched:
            sym = matched["symbol"]
            official_name = matched["company_name"]
            isin = matched["isin"]
            sector = (
                self.sector_by_symbol.get(sym)
                or self.sector_by_norm_name.get(normalize_company_key(official_name))
                or "Others"
            )
            sector_verified = (
                sym in self.sector_by_symbol
                or normalize_company_key(official_name) in self.sector_by_norm_name
            )
            return MappedCompany(
                company_name=official_name,
                symbol=sym,
                bse_code=bse_clean,
                isin=isin,
                sector=sector,
                mapping_status="VERIFIED_NSE_MASTER",
                sector_verified=sector_verified,
            )

        # Conservative non-guessing fallback
        if bse_clean and raw_name:
            sector = self.sector_by_norm_name.get(normalize_company_key(raw_name)) or "Others"
            return MappedCompany(
                company_name=raw_name,
                symbol=None,
                bse_code=bse_clean,
                isin=None,
                sector=sector,
                mapping_status="BSE_SCRIP_ONLY",
                sector_verified=normalize_company_key(raw_name) in self.sector_by_norm_name,
            )

        return MappedCompany(
            company_name=raw_name or "UNMAPPED ENTITY",
            symbol=None,
            bse_code=bse_clean,
            isin=None,
            sector="Others",
            mapping_status="UNMAPPED",
            sector_verified=False,
        )
