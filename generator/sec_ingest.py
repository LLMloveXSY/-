"""Programmatic SEC EDGAR XBRL ingestion + accounting-reconciled historical builder.

Fetches real public-company financial scale and ratios from the official SEC EDGAR
Company Facts JSON API (https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json),
caches responses locally for deterministic reproducibility, and constructs strictly
balanced 3-year historical financial statements (Income Statement, Balance Sheet,
Cash Flow Statement) using anonymized corporate identities to prevent memorization
leakage. Automatically falls back to calibrated sector priors when offline or when
scaling beyond the curated CIK pool.
"""

from __future__ import annotations

import json
import math
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

from generator.schema import (
    HistoricalBalanceRow,
    HistoricalCashFlowRow,
    HistoricalIncomeRow,
)

SEC_USER_AGENT = "DCFEvalResearchBenchmark/1.0 (academic-eval@dcfeval.local)"
DEFAULT_CACHE_DIR = Path(__file__).resolve().parent / "cache" / "sec"


@dataclass(frozen=True)
class SectorSeedProfile:
    sector: str
    cik: str  # 10-digit SEC CIK used as structural scale/ratio seed
    default_rev_m: float
    gm_range: Tuple[float, float]
    sga_pct_range: Tuple[float, float]
    rd_pct_range: Tuple[float, float]
    da_pct_range: Tuple[float, float]
    capex_pct_range: Tuple[float, float]
    sbc_pct_range: Tuple[float, float]
    dso_range: Tuple[float, float]
    dio_range: Tuple[float, float]
    dpo_range: Tuple[float, float]
    def_rev_pct_range: Tuple[float, float]
    debt_to_ebitda_range: Tuple[float, float]


# 12 diverse sectors paired with real public-company SEC CIKs for empirical scale/ratio seeding
SECTOR_PROFILES: Dict[str, SectorSeedProfile] = {
    "Consumer Staples": SectorSeedProfile(
        sector="Consumer Staples",
        cik="0000080424",  # Procter & Gamble
        default_rev_m=18500.0,
        gm_range=(0.50, 0.56),
        sga_pct_range=(0.24, 0.28),
        rd_pct_range=(0.02, 0.03),
        da_pct_range=(0.032, 0.042),
        capex_pct_range=(0.038, 0.048),
        sbc_pct_range=(0.008, 0.014),
        dso_range=(24.0, 34.0),
        dio_range=(52.0, 68.0),
        dpo_range=(68.0, 88.0),
        def_rev_pct_range=(0.005, 0.015),
        debt_to_ebitda_range=(1.6, 2.4),
    ),
    "Enterprise SaaS": SectorSeedProfile(
        sector="Enterprise SaaS",
        cik="0001108524",  # Salesforce
        default_rev_m=6400.0,
        gm_range=(0.76, 0.82),
        sga_pct_range=(0.36, 0.42),
        rd_pct_range=(0.15, 0.19),
        da_pct_range=(0.045, 0.065),
        capex_pct_range=(0.030, 0.045),
        sbc_pct_range=(0.075, 0.105),
        dso_range=(62.0, 82.0),
        dio_range=(0.0, 0.0),
        dpo_range=(28.0, 42.0),
        def_rev_pct_range=(0.38, 0.52),
        debt_to_ebitda_range=(0.8, 1.6),
    ),
    "Industrial Manufacturing": SectorSeedProfile(
        sector="Industrial Manufacturing",
        cik="0000018230",  # Caterpillar
        default_rev_m=14200.0,
        gm_range=(0.34, 0.40),
        sga_pct_range=(0.11, 0.14),
        rd_pct_range=(0.032, 0.045),
        da_pct_range=(0.042, 0.056),
        capex_pct_range=(0.052, 0.068),
        sbc_pct_range=(0.008, 0.015),
        dso_range=(48.0, 62.0),
        dio_range=(78.0, 98.0),
        dpo_range=(52.0, 68.0),
        def_rev_pct_range=(0.02, 0.05),
        debt_to_ebitda_range=(1.8, 2.8),
    ),
    "Specialty Retail": SectorSeedProfile(
        sector="Specialty Retail",
        cik="0000354950",  # Home Depot
        default_rev_m=11800.0,
        gm_range=(0.35, 0.41),
        sga_pct_range=(0.18, 0.22),
        rd_pct_range=(0.005, 0.010),
        da_pct_range=(0.026, 0.036),
        capex_pct_range=(0.030, 0.042),
        sbc_pct_range=(0.006, 0.012),
        dso_range=(8.0, 14.0),
        dio_range=(70.0, 92.0),
        dpo_range=(42.0, 58.0),
        def_rev_pct_range=(0.015, 0.030),
        debt_to_ebitda_range=(1.8, 2.6),
    ),
    "Semiconductors": SectorSeedProfile(
        sector="Semiconductors",
        cik="0000006951",  # Applied Materials
        default_rev_m=9600.0,
        gm_range=(0.48, 0.55),
        sga_pct_range=(0.09, 0.12),
        rd_pct_range=(0.12, 0.16),
        da_pct_range=(0.048, 0.065),
        capex_pct_range=(0.060, 0.085),
        sbc_pct_range=(0.025, 0.040),
        dso_range=(55.0, 72.0),
        dio_range=(95.0, 125.0),
        dpo_range=(45.0, 60.0),
        def_rev_pct_range=(0.05, 0.10),
        debt_to_ebitda_range=(0.7, 1.4),
    ),
    "Medical Technology": SectorSeedProfile(
        sector="Medical Technology",
        cik="0000310764",  # Stryker
        default_rev_m=8900.0,
        gm_range=(0.64, 0.70),
        sga_pct_range=(0.31, 0.36),
        rd_pct_range=(0.075, 0.095),
        da_pct_range=(0.045, 0.060),
        capex_pct_range=(0.042, 0.055),
        sbc_pct_range=(0.015, 0.025),
        dso_range=(54.0, 68.0),
        dio_range=(110.0, 145.0),
        dpo_range=(40.0, 54.0),
        def_rev_pct_range=(0.02, 0.04),
        debt_to_ebitda_range=(1.8, 2.7),
    ),
    "Cloud Infrastructure": SectorSeedProfile(
        sector="Cloud Infrastructure",
        cik="0001640147",  # Snowflake
        default_rev_m=2850.0,
        gm_range=(0.68, 0.74),
        sga_pct_range=(0.44, 0.50),
        rd_pct_range=(0.24, 0.30),
        da_pct_range=(0.065, 0.085),
        capex_pct_range=(0.095, 0.130),
        sbc_pct_range=(0.110, 0.150),
        dso_range=(58.0, 76.0),
        dio_range=(0.0, 0.0),
        dpo_range=(32.0, 48.0),
        def_rev_pct_range=(0.42, 0.56),
        debt_to_ebitda_range=(0.4, 1.0),
    ),
    "Biopharma": SectorSeedProfile(
        sector="Biopharma",
        cik="0000872589",  # Regeneron
        default_rev_m=7200.0,
        gm_range=(0.78, 0.85),
        sga_pct_range=(0.19, 0.24),
        rd_pct_range=(0.24, 0.30),
        da_pct_range=(0.038, 0.052),
        capex_pct_range=(0.050, 0.068),
        sbc_pct_range=(0.045, 0.065),
        dso_range=(68.0, 88.0),
        dio_range=(120.0, 165.0),
        dpo_range=(45.0, 62.0),
        def_rev_pct_range=(0.03, 0.06),
        debt_to_ebitda_range=(0.8, 1.6),
    ),
    "Global E-Commerce": SectorSeedProfile(
        sector="Global E-Commerce",
        cik="0001018724",  # Amazon
        default_rev_m=15600.0,
        gm_range=(0.44, 0.50),
        sga_pct_range=(0.28, 0.33),
        rd_pct_range=(0.12, 0.16),
        da_pct_range=(0.055, 0.072),
        capex_pct_range=(0.070, 0.092),
        sbc_pct_range=(0.038, 0.055),
        dso_range=(22.0, 32.0),
        dio_range=(34.0, 48.0),
        dpo_range=(78.0, 98.0),
        def_rev_pct_range=(0.08, 0.14),
        debt_to_ebitda_range=(1.4, 2.2),
    ),
    "Energy & Power Infrastructure": SectorSeedProfile(
        sector="Energy & Power Infrastructure",
        cik="0000753308",  # NextEra Energy
        default_rev_m=12400.0,
        gm_range=(0.56, 0.63),
        sga_pct_range=(0.10, 0.13),
        rd_pct_range=(0.010, 0.018),
        da_pct_range=(0.125, 0.155),
        capex_pct_range=(0.140, 0.175),
        sbc_pct_range=(0.008, 0.015),
        dso_range=(36.0, 48.0),
        dio_range=(28.0, 42.0),
        dpo_range=(44.0, 58.0),
        def_rev_pct_range=(0.015, 0.030),
        debt_to_ebitda_range=(3.0, 4.0),
    ),
    "Automotive Technology": SectorSeedProfile(
        sector="Automotive Technology",
        cik="0001318605",  # Tesla
        default_rev_m=8400.0,
        gm_range=(0.24, 0.30),
        sga_pct_range=(0.13, 0.16),
        rd_pct_range=(0.11, 0.14),
        da_pct_range=(0.058, 0.075),
        capex_pct_range=(0.085, 0.110),
        sbc_pct_range=(0.025, 0.040),
        dso_range=(20.0, 30.0),
        dio_range=(48.0, 66.0),
        dpo_range=(60.0, 78.0),
        def_rev_pct_range=(0.04, 0.08),
        debt_to_ebitda_range=(1.2, 2.0),
    ),
    "Telecom & Data Centers": SectorSeedProfile(
        sector="Telecom & Data Centers",
        cik="0001053507",  # American Tower
        default_rev_m=10800.0,
        gm_range=(0.68, 0.74),
        sga_pct_range=(0.11, 0.14),
        rd_pct_range=(0.015, 0.025),
        da_pct_range=(0.155, 0.195),
        capex_pct_range=(0.145, 0.180),
        sbc_pct_range=(0.012, 0.020),
        dso_range=(30.0, 44.0),
        dio_range=(0.0, 0.0),
        dpo_range=(48.0, 64.0),
        def_rev_pct_range=(0.06, 0.11),
        debt_to_ebitda_range=(3.2, 4.4),
    ),
}


@dataclass
class ExtractedEmpiricalAnchor:
    """Empirical revenue scale and margin/working-capital ratios from SEC XBRL or prior."""

    rev_3y_m: List[float]  # 3 years of revenue in USD millions
    gross_margin: float
    sga_pct: float
    rd_pct: float
    da_pct: float
    capex_pct: float
    sbc_pct: float
    dso: float
    dio: float
    dpo: float
    def_rev_pct: float
    source_provenance: str
    source_cik: Optional[str]
    source_fiscal_years: Optional[List[int]]


def _extract_annual_series(
    us_gaap: dict,
    tag_candidates: List[str],
    min_year: int = 2020,
) -> Dict[int, float]:
    """Extract annual (10-K / FY) USD series in millions from SEC companyfacts JSON."""
    best: Dict[int, float] = {}
    for tag in tag_candidates:
        node = us_gaap.get(tag)
        if not node:
            continue
        usd_entries = node.get("units", {}).get("USD", [])
        series: Dict[int, Tuple[str, float]] = {}
        for item in usd_entries:
            form = item.get("form", "")
            fp = item.get("fp", "")
            fy = item.get("fy")
            val = item.get("val")
            end = item.get("end", "")
            if form not in ("10-K", "10-K/A") or fp != "FY" or fy is None or val is None:
                continue
            if not isinstance(fy, int) or fy < min_year:
                continue
            # Prefer full-year duration entries (~330-380 days) when start is present
            start = item.get("start")
            if start and end:
                try:
                    sy, sm, sd = map(int, start.split("-"))
                    ey, em, ed = map(int, end.split("-"))
                    approx_days = (ey - sy) * 365 + (em - sm) * 30 + (ed - sd)
                    if approx_days < 300 or approx_days > 400:
                        continue
                except Exception:
                    pass
            # Keep the most recently filed / end-dated observation per fiscal year
            filed = item.get("filed", "")
            if fy not in series or filed > series[fy][0]:
                series[fy] = (filed, float(val) / 1e6)
        if len(series) >= 3:
            best = {k: v[1] for k, v in series.items()}
            break
    return best


def fetch_sec_company_facts(
    cik: str,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    allow_network: bool = True,
    timeout_sec: float = 15.0,
) -> Optional[dict]:
    """Fetch SEC EDGAR companyfacts JSON with local disk caching."""
    cik_padded = cik.zfill(10)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"CIK{cik_padded}.json"
    if cache_file.exists():
        try:
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    if not allow_network:
        return None
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik_padded}.json"
    headers = {"User-Agent": SEC_USER_AGENT, "Accept-Encoding": "gzip, deflate"}
    try:
        resp = requests.get(url, headers=headers, timeout=timeout_sec)
        if resp.status_code == 200:
            data = resp.json()
            cache_file.write_text(json.dumps(data), encoding="utf-8")
            time.sleep(0.15)  # Respect SEC EDGAR fair access rate limit (<10 req/s)
            return data
    except Exception:
        return None
    return None


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def extract_empirical_anchor(
    profile: SectorSeedProfile,
    rng: random.Random,
    allow_network: bool = True,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    scale_jitter: float = 1.0,
) -> ExtractedEmpiricalAnchor:
    """Extract an empirical financial anchor from SEC EDGAR XBRL, clamped to clean priors."""
    facts = fetch_sec_company_facts(profile.cik, cache_dir=cache_dir, allow_network=allow_network)
    if facts and "facts" in facts and "us-gaap" in facts["facts"]:
        us_gaap = facts["facts"]["us-gaap"]
        rev_map = _extract_annual_series(
            us_gaap,
            [
                "RevenueFromContractWithCustomerExcludingAssessedTax",
                "Revenues",
                "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax",
            ],
        )
        years = sorted(rev_map.keys())
        if len(years) >= 3:
            last3 = years[-3:]
            raw_revs = [rev_map[y] for y in last3]
            if all(r > 100.0 for r in raw_revs):
                # Normalize scale slightly if giant mega-cap so numbers stay crisp ($1B-$60B)
                scale_factor = scale_jitter
                if raw_revs[-1] > 80000.0:
                    scale_factor *= 25000.0 / raw_revs[-1]
                rev_3y = [round(r * scale_factor, 1) for r in raw_revs]

                gp_map = _extract_annual_series(us_gaap, ["GrossProfit"])
                cogs_map = _extract_annual_series(
                    us_gaap, ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold"]
                )
                sga_map = _extract_annual_series(
                    us_gaap, ["SellingGeneralAndAdministrativeExpense", "GeneralAndAdministrativeExpense"]
                )
                rd_map = _extract_annual_series(us_gaap, ["ResearchAndDevelopmentExpense"])
                da_map = _extract_annual_series(
                    us_gaap,
                    [
                        "DepreciationDepletionAndAmortization",
                        "DepreciationAndAmortization",
                        "Depreciation",
                    ],
                )
                capex_map = _extract_annual_series(
                    us_gaap,
                    [
                        "PaymentsToAcquirePropertyPlantAndEquipment",
                        "PaymentsToAcquireProductiveAssets",
                    ],
                )
                sbc_map = _extract_annual_series(
                    us_gaap, ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"]
                )
                ar_map = _extract_annual_series(
                    us_gaap, ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"]
                )
                inv_map = _extract_annual_series(us_gaap, ["InventoryNet"])
                ap_map = _extract_annual_series(us_gaap, ["AccountsPayableCurrent"])

                y_last = last3[-1]
                r_last = raw_revs[-1]

                # Gross margin (excluding D&A)
                if y_last in gp_map and gp_map[y_last] > 0:
                    raw_gm = gp_map[y_last] / r_last
                elif y_last in cogs_map and cogs_map[y_last] > 0:
                    raw_gm = 1.0 - cogs_map[y_last] / r_last
                else:
                    raw_gm = rng.uniform(*profile.gm_range)
                gm = round(_clamp(raw_gm, profile.gm_range[0], profile.gm_range[1]), 4)

                raw_sga = (sga_map[y_last] / r_last) if y_last in sga_map else rng.uniform(*profile.sga_pct_range)
                sga = round(_clamp(raw_sga, profile.sga_pct_range[0], profile.sga_pct_range[1]), 4)

                raw_rd = (rd_map[y_last] / r_last) if y_last in rd_map else rng.uniform(*profile.rd_pct_range)
                rd = round(_clamp(raw_rd, profile.rd_pct_range[0], profile.rd_pct_range[1]), 4)

                raw_da = (da_map[y_last] / r_last) if y_last in da_map else rng.uniform(*profile.da_pct_range)
                da = round(_clamp(raw_da, profile.da_pct_range[0], profile.da_pct_range[1]), 4)

                raw_capex = (
                    abs(capex_map[y_last]) / r_last if y_last in capex_map else rng.uniform(*profile.capex_pct_range)
                )
                capex = round(_clamp(raw_capex, profile.capex_pct_range[0], profile.capex_pct_range[1]), 4)

                raw_sbc = (sbc_map[y_last] / r_last) if y_last in sbc_map else rng.uniform(*profile.sbc_pct_range)
                sbc = round(_clamp(raw_sbc, profile.sbc_pct_range[0], profile.sbc_pct_range[1]), 4)

                cogs_last = r_last * (1.0 - gm)
                raw_dso = (ar_map[y_last] / r_last * 365.0) if y_last in ar_map else rng.uniform(*profile.dso_range)
                dso = round(_clamp(raw_dso, profile.dso_range[0], profile.dso_range[1]), 1)

                if profile.dio_range[1] <= 0.1:
                    dio = 0.0
                else:
                    raw_dio = (
                        (inv_map[y_last] / cogs_last * 365.0)
                        if y_last in inv_map and cogs_last > 0
                        else rng.uniform(*profile.dio_range)
                    )
                    dio = round(_clamp(raw_dio, profile.dio_range[0], profile.dio_range[1]), 1)

                raw_dpo = (
                    (ap_map[y_last] / cogs_last * 365.0)
                    if y_last in ap_map and cogs_last > 0
                    else rng.uniform(*profile.dpo_range)
                )
                dpo = round(_clamp(raw_dpo, profile.dpo_range[0], profile.dpo_range[1]), 1)
                def_rev = round(rng.uniform(*profile.def_rev_pct_range), 4)

                return ExtractedEmpiricalAnchor(
                    rev_3y_m=rev_3y,
                    gross_margin=gm,
                    sga_pct=sga,
                    rd_pct=rd,
                    da_pct=da,
                    capex_pct=capex,
                    sbc_pct=sbc,
                    dso=dso,
                    dio=dio,
                    dpo=dpo,
                    def_rev_pct=def_rev,
                    source_provenance=f"sec_edgar_xbrl:CIK{profile.cik.zfill(10)}",
                    source_cik=profile.cik.zfill(10),
                    source_fiscal_years=last3,
                )

    # Calibrated parametric fallback (deterministic, offline-ready, infinitely scalable)
    base_rev = profile.default_rev_m * rng.uniform(0.72, 1.38) * scale_jitter
    g1 = rng.uniform(0.05, 0.14)
    g2 = rng.uniform(0.04, 0.13)
    rev_3y = [
        round(base_rev / ((1.0 + g1) * (1.0 + g2)), 1),
        round(base_rev / (1.0 + g2), 1),
        round(base_rev, 1),
    ]
    return ExtractedEmpiricalAnchor(
        rev_3y_m=rev_3y,
        gross_margin=round(rng.uniform(*profile.gm_range), 4),
        sga_pct=round(rng.uniform(*profile.sga_pct_range), 4),
        rd_pct=round(rng.uniform(*profile.rd_pct_range), 4),
        da_pct=round(rng.uniform(*profile.da_pct_range), 4),
        capex_pct=round(rng.uniform(*profile.capex_pct_range), 4),
        sbc_pct=round(rng.uniform(*profile.sbc_pct_range), 4),
        dso=round(rng.uniform(*profile.dso_range), 1),
        dio=0.0 if profile.dio_range[1] <= 0.1 else round(rng.uniform(*profile.dio_range), 1),
        dpo=round(rng.uniform(*profile.dpo_range), 1),
        def_rev_pct=round(rng.uniform(*profile.def_rev_pct_range), 4),
        source_provenance=f"parametric_sector:{profile.sector.lower().replace(' ', '_')}",
        source_cik=None,
        source_fiscal_years=None,
    )


def build_reconciled_historical_statements(
    anchor: ExtractedEmpiricalAnchor,
    rng: random.Random,
    *,
    has_historical_normalization: bool,
    loss_making_base: bool,
    total_debt_fy24: float,
    short_term_debt_fy24: float,
    finance_leases_fy24: float,
    convertible_carrying_fy24: float,
    preferred_stock_fy24: float,
    nci_fy24: float,
    unfunded_pension_fy24: float,
    equity_method_inv_fy24: float,
    restricted_cash_fy24: float,
    pretax_kd_approx: float,
    hist_years: List[str],
) -> Tuple[List[HistoricalIncomeRow], List[HistoricalBalanceRow], List[HistoricalCashFlowRow]]:
    """Build 3 years of strictly accounting-balanced historical IS, BS, and CFS.

    All accounting identities hold exactly:
      - Gross Profit = Revenue - COGS
      - EBITDA = Gross Profit - SG&A - R&D (COGS/SG&A/R&D exclude D&A)
      - EBIT = EBITDA - D&A
      - Total Assets = Total Liabilities + Total Equity (every year)
      - CFO + CFI + CFF = Net Change in Cash (every year)
    """
    is_rows: List[HistoricalIncomeRow] = []
    bs_rows: List[HistoricalBalanceRow] = []
    cf_rows: List[HistoricalCashFlowRow] = []

    prepaid_pct = round(rng.uniform(0.018, 0.032), 4)
    accrued_pct_opex = round(rng.uniform(0.14, 0.22), 4)

    # Ensure long-term debt (non-convertible) is non-negative
    lt_debt_fy24 = max(
        0.0,
        round(total_debt_fy24 - short_term_debt_fy24 - finance_leases_fy24 - convertible_carrying_fy24, 2),
    )

    prev_cash: Optional[float] = None
    prev_nwc: Optional[float] = None
    prev_net_ppe: Optional[float] = None

    for idx, yr in enumerate(hist_years):
        rev = round(anchor.rev_3y_m[idx], 2)
        # Slight historical operating drift toward FY2024 anchor
        drift = (idx - 2) * rng.uniform(-0.008, 0.008)
        gm = _clamp(anchor.gross_margin + drift, 0.20, 0.88)
        cogs = round(rev * (1.0 - gm), 2)
        gp = round(rev - cogs, 2)

        # If loss-making base (for NOL tasks), elevate early OpEx so FY2024 EBIT is negative
        if loss_making_base:
            target_ebit_margin = -0.055 + 0.01 * idx  # Still slightly negative in FY2024
            needed_opex_pct = max(0.20, gm - anchor.da_pct - target_ebit_margin)
            rd_share = anchor.rd_pct / max(0.01, anchor.sga_pct + anchor.rd_pct)
            rd_clean = round(rev * needed_opex_pct * rd_share, 2)
            sga_clean = round(rev * needed_opex_pct * (1.0 - rd_share), 2)
        else:
            sga_clean = round(rev * _clamp(anchor.sga_pct - drift * 0.5, 0.07, 0.50), 2)
            rd_clean = round(rev * _clamp(anchor.rd_pct, 0.005, 0.32), 2)

        # Optional one-time restructuring embedded inside reported SG&A (explicitly noted in memo)
        one_time = 0.0
        if has_historical_normalization:
            if idx == 1:
                one_time = round(rev * rng.uniform(0.018, 0.028), 2)
            elif idx == 2:
                one_time = round(rev * rng.uniform(0.022, 0.034), 2)

        sga_rep = round(sga_clean + one_time, 2)
        rd_rep = rd_clean
        sbc_memo = round(rev * anchor.sbc_pct, 2)

        ebitda_rep = round(gp - sga_rep - rd_rep, 2)
        da = round(rev * anchor.da_pct, 2)
        ebit_rep = round(ebitda_rep - da, 2)

        # Scale historical debt smoothly up to FY2024 exact debt structure
        hist_debt_mult = 0.88 + 0.06 * idx
        st_debt = round(short_term_debt_fy24 * hist_debt_mult, 2) if idx < 2 else round(short_term_debt_fy24, 2)
        lt_debt = round(lt_debt_fy24 * hist_debt_mult, 2) if idx < 2 else round(lt_debt_fy24, 2)
        fin_lease = round(finance_leases_fy24 * hist_debt_mult, 2) if idx < 2 else round(finance_leases_fy24, 2)
        conv_debt = (
            round(convertible_carrying_fy24, 2)
            if (idx == 2 or convertible_carrying_fy24 == 0.0)
            else round(convertible_carrying_fy24, 2)
        )
        yr_total_debt = st_debt + lt_debt + fin_lease + conv_debt

        interest = round(yr_total_debt * pretax_kd_approx, 2)
        ebt = round(ebit_rep - interest, 2)
        tax = round(max(0.0, ebt) * 0.21, 2)
        ni = round(ebt - tax, 2)

        is_rows.append(
            HistoricalIncomeRow(
                year=yr,
                revenue=rev,
                cogs=cogs,
                gross_profit=gp,
                sga_reported=sga_rep,
                rd_reported=rd_rep,
                one_time_restructuring=one_time,
                sbc_memo=sbc_memo,
                ebitda_reported=ebitda_rep,
                da=da,
                ebit_reported=ebit_rep,
                interest_expense=interest,
                ebt=ebt,
                income_tax=tax,
                net_income=ni,
            )
        )

        # Balance sheet operating items
        ar = round(rev * anchor.dso / 365.0, 2)
        inv = round(cogs * anchor.dio / 365.0, 2)
        prepaid = round(rev * prepaid_pct, 2)
        ap = round(cogs * anchor.dpo / 365.0, 2)
        def_rev = round(rev * anchor.def_rev_pct, 2)
        accrued = round((sga_clean + rd_clean) * accrued_pct_opex, 2)
        nwc = round((ar + inv + prepaid) - (ap + def_rev + accrued), 2)

        # Cash & marketable securities
        if idx == 0:
            cash = round(rev * rng.uniform(0.11, 0.18), 2)
        else:
            cash = round(prev_cash + rev * rng.uniform(0.015, 0.035), 2)  # type: ignore[operator]
        mkt_sec = round(rev * rng.uniform(0.04, 0.09), 2)
        restr_cash = round(restricted_cash_fy24 * (0.90 + 0.05 * idx), 2) if idx < 2 else round(restricted_cash_fy24, 2)

        total_ca = round(cash + mkt_sec + restr_cash + ar + inv + prepaid, 2)

        # Net PP&E roll-forward consistent with CapEx and D&A
        capex = round(rev * anchor.capex_pct, 2)
        if idx == 0:
            net_ppe = round(da * rng.uniform(6.5, 9.5), 2)
        else:
            net_ppe = round(max(da * 2.0, prev_net_ppe + capex - da), 2)  # type: ignore[operator]

        eq_inv = round(equity_method_inv_fy24 * (0.92 + 0.04 * idx), 2) if idx < 2 else round(equity_method_inv_fy24, 2)
        goodwill = round(rev * rng.uniform(0.22, 0.45), 2)
        other_nca = round(rev * rng.uniform(0.06, 0.12), 2)
        total_assets = round(total_ca + net_ppe + eq_inv + goodwill + other_nca, 2)

        total_cl = round(ap + def_rev + accrued + st_debt, 2)
        pension = round(unfunded_pension_fy24, 2)
        other_ncl = round(rev * rng.uniform(0.04, 0.08), 2)
        total_liab = round(total_cl + lt_debt + fin_lease + conv_debt + pension + other_ncl, 2)

        pref = round(preferred_stock_fy24, 2)
        nci = round(nci_fy24, 2)
        common_eq = round(total_assets - total_liab - pref - nci, 2)
        # Ensure healthy positive common equity
        if common_eq < rev * 0.15:
            bump = round(rev * 0.25 - common_eq, 2)
            goodwill = round(goodwill + bump, 2)
            total_assets = round(total_ca + net_ppe + eq_inv + goodwill + other_nca, 2)
            common_eq = round(total_assets - total_liab - pref - nci, 2)
        total_eq = round(pref + common_eq + nci, 2)
        assert math.isclose(total_assets, total_liab + total_eq, abs_tol=0.02), "BS out of balance!"

        bs_rows.append(
            HistoricalBalanceRow(
                year=yr,
                cash_and_equivalents=cash,
                marketable_securities=mkt_sec,
                restricted_cash=restr_cash,
                accounts_receivable=ar,
                inventory=inv,
                prepaid_and_other_ca=prepaid,
                total_current_assets=total_ca,
                net_ppe=net_ppe,
                equity_method_investments=eq_inv,
                goodwill_and_intangibles=goodwill,
                other_noncurrent_assets=other_nca,
                total_assets=total_assets,
                accounts_payable=ap,
                deferred_revenue=def_rev,
                accrued_expenses=accrued,
                short_term_debt_and_cpltd=st_debt,
                total_current_liabilities=total_cl,
                long_term_debt=lt_debt,
                finance_lease_liabilities=fin_lease,
                convertible_notes_carrying=conv_debt,
                unfunded_pension_liability=pension,
                other_noncurrent_liabilities=other_ncl,
                total_liabilities=total_liab,
                preferred_stock=pref,
                common_equity=common_eq,
                non_controlling_interest=nci,
                total_equity=total_eq,
            )
        )

        # Reconciled Cash Flow Statement
        chg_nwc_cf = round(-(nwc - prev_nwc), 2) if prev_nwc is not None else round(-rev * 0.01, 2)
        other_ocf = round(rev * rng.uniform(-0.005, 0.01), 2)
        cfo = round(ni + da + sbc_memo + chg_nwc_cf + other_ocf, 2)
        other_icf = round(-rev * rng.uniform(0.005, 0.015), 2)
        cfi = round(-capex + other_icf, 2)
        net_chg_cash = round(cash - prev_cash, 2) if prev_cash is not None else round(cfo + cfi - rev * 0.02, 2)
        cff = round(net_chg_cash - cfo - cfi, 2)
        debt_iss = round(cff * 0.4, 2)
        div_buyback = round(cff - debt_iss, 2)

        cf_rows.append(
            HistoricalCashFlowRow(
                year=yr,
                net_income=ni,
                da=da,
                sbc=sbc_memo,
                change_in_nwc=chg_nwc_cf,
                other_operating_cf=other_ocf,
                cfo=cfo,
                capex=capex,
                other_investing_cf=other_icf,
                cfi=cfi,
                debt_issuance_net=debt_iss,
                dividends_and_buybacks=div_buyback,
                cff=cff,
                net_change_in_cash=net_chg_cash,
            )
        )

        prev_cash = cash
        prev_nwc = nwc
        prev_net_ppe = net_ppe

    return is_rows, bs_rows, cf_rows
