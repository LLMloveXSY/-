"""Compositional high-difficulty DCF task blueprint & parameter sampler.

Generates 12 curated multi-sector, multi-tier task specs by default (4 Medium-Hard,
4 Hard, 4 Frontier) AND scales procedurally to arbitrary N tasks with zero human
intervention via deterministic seeding.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from generator.dcf_engine import solve_dcf
from generator.schema import (
    CompanyProfile,
    DebtTranche,
    DifficultyTier,
    DriverForecast,
    FXCurve,
    FeatureConfig,
    OperatingAssumptions,
    OptionTranche,
    PeerComp,
    SegmentForecast,
    TaskSpec,
    WACCAndCapitalAssumptions,
)
from generator.sec_ingest import (
    DEFAULT_CACHE_DIR,
    SECTOR_PROFILES,
    build_reconciled_historical_statements,
    extract_empirical_anchor,
)


@dataclass(frozen=True)
class TaskBlueprint:
    slug: str
    company_name: str
    ticker_alias: str
    sector: str
    difficulty: DifficultyTier
    description: str
    features: FeatureConfig
    loss_making_base: bool = False
    convertible_target_itm: bool = True  # Only used when has_convertible_debt=True


# 12 curated orthogonal high-difficulty archetypes covering all 8 financial modeling modules
CURATED_BLUEPRINTS: List[TaskBlueprint] = [
    # --- TIER 1: MEDIUM-HARD (4 tasks) ---
    TaskBlueprint(
        slug="consumer_staples",
        company_name="Meridian Consumer Brands Inc.",
        ticker_alias="MCBI",
        sector="Consumer Staples",
        difficulty="medium_hard",
        description="Global household & personal care manufacturer operating across 3 product divisions.",
        features=FeatureConfig(
            revenue_mode="multi_segment",
            has_fx_segment=False,
            has_historical_normalization=False,
            da_mode="pct_of_rev",
            sbc_mode="add_back",
            tax_mode="flat",
            discounting_convention="end_of_year",
            stub_fraction=1.0,
            peer_beta_agg="median",
            tv_mode="pgm_only",
            tv_pgm_weight=1.0,
            has_restricted_cash_trap=True,
            sensitivity_col_param="terminal_growth",
        ),
    ),
    TaskBlueprint(
        slug="enterprise_saas",
        company_name="Stratos Cloud Software Corp.",
        ticker_alias="STCS",
        sector="Enterprise SaaS",
        difficulty="medium_hard",
        description="B2B enterprise workflow SaaS vendor with recurring ARR, high deferred revenue, and significant SBC.",
        features=FeatureConfig(
            revenue_mode="saas_drivers",
            has_fx_segment=False,
            has_historical_normalization=False,
            da_mode="pct_of_rev",
            sbc_mode="real_expense",  # Key test: do NOT add back SBC!
            tax_mode="flat",
            discounting_convention="mid_year",
            stub_fraction=1.0,
            peer_beta_agg="mean",
            tv_mode="pgm_only",
            tv_pgm_weight=1.0,
            has_restricted_cash_trap=True,
            sensitivity_col_param="terminal_growth",
        ),
    ),
    TaskBlueprint(
        slug="industrial_mfg",
        company_name="Vanguard Heavy Machinery Co.",
        ticker_alias="VHMC",
        sector="Industrial Manufacturing",
        difficulty="medium_hard",
        description="Capital-intensive industrial equipment OEM modeled via unit volume, ASP, and a PP&E depreciation waterfall.",
        features=FeatureConfig(
            revenue_mode="volume_price",
            has_fx_segment=False,
            has_historical_normalization=False,
            da_mode="ppe_waterfall",
            capex_first_year_dep_factor=1.0,
            sbc_mode="add_back",
            tax_mode="flat",
            discounting_convention="end_of_year",
            stub_fraction=1.0,
            peer_beta_agg="median",
            tv_mode="blended_ebitda",
            tv_pgm_weight=0.5,
            has_restricted_cash_trap=True,
            sensitivity_col_param="exit_multiple",
        ),
    ),
    TaskBlueprint(
        slug="specialty_retail",
        company_name="Crestline Home Retail Holdings",
        ticker_alias="CLHR",
        sector="Specialty Retail",
        difficulty="medium_hard",
        description="Multi-region specialty home improvement retailer with store count expansion, SSSG, historical restructuring charges, and finance leases.",
        features=FeatureConfig(
            revenue_mode="store_sssg",
            has_fx_segment=False,
            has_historical_normalization=True,
            da_mode="pct_of_rev",
            sbc_mode="add_back",
            tax_mode="flat",
            discounting_convention="mid_year",
            stub_fraction=1.0,
            peer_beta_agg="median",
            tv_mode="blended_ebitda",
            tv_pgm_weight=0.5,
            has_restricted_cash_trap=True,
            sensitivity_col_param="exit_multiple",
        ),
    ),
    # --- TIER 2: HARD (4 tasks) ---
    TaskBlueprint(
        slug="semiconductors",
        company_name="Kestrel Wafer Systems Inc.",
        ticker_alias="KWSI",
        sector="Semiconductors",
        difficulty="hard",
        description="Precision semiconductor lithography and metrology toolmaker with 3 business segments, half-year CapEx depreciation waterfall, and multi-tranche TSM options.",
        features=FeatureConfig(
            revenue_mode="multi_segment",
            has_fx_segment=False,
            has_historical_normalization=True,
            da_mode="ppe_waterfall",
            capex_first_year_dep_factor=0.5,  # Half-year depreciation in placed-in-service year
            sbc_mode="real_expense",
            tax_mode="flat",
            discounting_convention="mid_year",
            stub_fraction=1.0,
            peer_beta_agg="median",
            tv_mode="blended_ebitda",
            tv_pgm_weight=0.6,
            has_equity_method_inv=True,
            has_restricted_cash_trap=True,
            sensitivity_col_param="terminal_growth",
        ),
    ),
    TaskBlueprint(
        slug="medtech_fx",
        company_name="Aurelia Surgical Technologies",
        ticker_alias="ASTX",
        sector="Medical Technology",
        difficulty="hard",
        description="Multinational medical device company with an EUR-denominated EMEA segment, expiring tax holiday (step-change rate), NCI, and equity method affiliates.",
        features=FeatureConfig(
            revenue_mode="multi_segment",
            has_fx_segment=True,
            has_historical_normalization=False,
            da_mode="pct_of_rev",
            sbc_mode="add_back",
            tax_mode="step_change",
            discounting_convention="mid_year",
            stub_fraction=1.0,
            peer_beta_agg="mean",
            has_size_or_crp=True,
            tv_mode="blended_ebit",
            tv_pgm_weight=0.5,
            has_equity_method_inv=True,
            has_nci=True,
            has_restricted_cash_trap=True,
            sensitivity_col_param="exit_multiple",
        ),
    ),
    TaskBlueprint(
        slug="cloud_infra_nol",
        company_name="Hyperion Data Infrastructure",
        ticker_alias="HYDI",
        sector="Cloud Infrastructure",
        difficulty="hard",
        description="High-growth cloud data platform transitioning from operating losses to profitability with TCJA 80% NOL carryforward utilization, PP&E waterfall, and non-addback SBC.",
        features=FeatureConfig(
            revenue_mode="saas_drivers",
            has_fx_segment=False,
            has_historical_normalization=False,
            da_mode="ppe_waterfall",
            capex_first_year_dep_factor=1.0,
            sbc_mode="real_expense",
            tax_mode="nol_80_cap",
            discounting_convention="mid_year",
            stub_fraction=1.0,
            peer_beta_agg="median",
            tv_mode="pgm_only",
            tv_pgm_weight=1.0,
            has_restricted_cash_trap=True,
            sensitivity_col_param="terminal_growth",
        ),
        loss_making_base=True,
    ),
    TaskBlueprint(
        slug="biopharma_stub",
        company_name="Helios Therapeutics Group",
        ticker_alias="HLTG",
        sector="Biopharma",
        difficulty="hard",
        description="Commercial-stage specialty biopharma valued as of September 30, 2025 (Q4 stub period) with 3-component WACC including preferred equity and multi-product segments.",
        features=FeatureConfig(
            revenue_mode="multi_segment",
            has_fx_segment=False,
            has_historical_normalization=True,
            da_mode="pct_of_rev",
            sbc_mode="add_back",
            tax_mode="step_change",
            discounting_convention="end_of_year",
            stub_fraction=0.25,  # Valuation date: Sep 30, 2025
            peer_beta_agg="median",
            has_preferred_equity=True,
            has_size_or_crp=True,
            tv_mode="blended_ebitda",
            tv_pgm_weight=0.5,
            has_nci=True,
            has_restricted_cash_trap=True,
            sensitivity_col_param="terminal_growth",
        ),
    ),
    # --- TIER 3: FRONTIER (4 tasks) ---
    TaskBlueprint(
        slug="global_ecommerce_frontier",
        company_name="NordStar Commerce Platform",
        ticker_alias="NSCP",
        sector="Global E-Commerce",
        difficulty="frontier",
        description="Cross-border marketplace with EUR international division, historical restructuring normalization, NOL 80% carryforward cap, negative NWC dynamics, and June 30 mid-year stub discounting.",
        features=FeatureConfig(
            revenue_mode="multi_segment",
            has_fx_segment=True,
            has_historical_normalization=True,
            da_mode="ppe_waterfall",
            capex_first_year_dep_factor=0.5,
            sbc_mode="real_expense",
            tax_mode="nol_80_cap",
            discounting_convention="mid_year",
            stub_fraction=0.50,  # Valuation date: Jun 30, 2025
            peer_beta_agg="median",
            has_size_or_crp=True,
            tv_mode="blended_ebitda",
            tv_pgm_weight=0.5,
            has_equity_method_inv=True,
            has_nci=True,
            has_restricted_cash_trap=True,
            sensitivity_col_param="terminal_growth",
        ),
        loss_making_base=True,
    ),
    TaskBlueprint(
        slug="energy_power_frontier",
        company_name="Solstice Grid & Power Corp.",
        ticker_alias="SGPC",
        sector="Energy & Power Infrastructure",
        difficulty="frontier",
        description="Regulated and renewable power generator modeled via MWh output x realized tariff, PP&E waterfall, 3-component WACC with CRP + Size Premium + Preferred Stock, and after-tax unfunded pension liability.",
        features=FeatureConfig(
            revenue_mode="volume_price",
            has_fx_segment=True,
            has_historical_normalization=False,
            da_mode="ppe_waterfall",
            capex_first_year_dep_factor=1.0,
            sbc_mode="add_back",
            tax_mode="step_change",
            discounting_convention="mid_year",
            stub_fraction=0.50,
            peer_beta_agg="mean",
            has_preferred_equity=True,
            has_size_or_crp=True,
            tv_mode="blended_ebitda",
            tv_pgm_weight=0.4,
            has_unfunded_pension=True,
            has_equity_method_inv=True,
            has_nci=True,
            has_restricted_cash_trap=True,
            sensitivity_col_param="exit_multiple",
        ),
    ),
    TaskBlueprint(
        slug="autotech_convertible_itm",
        company_name="Veloce Mobility & Autonomy",
        ticker_alias="VLMA",
        sector="Automotive Technology",
        difficulty="frontier",
        description="Electric & autonomous vehicle systems manufacturer with EUR export unit, early-year NOL 80% tax shield, mid-year stub discounting, and in-the-money convertible notes requiring If-Converted dilution.",
        features=FeatureConfig(
            revenue_mode="multi_segment",
            has_fx_segment=True,
            has_historical_normalization=True,
            da_mode="ppe_waterfall",
            capex_first_year_dep_factor=0.5,
            sbc_mode="real_expense",
            tax_mode="nol_80_cap",
            discounting_convention="mid_year",
            stub_fraction=0.25,
            peer_beta_agg="median",
            has_size_or_crp=True,
            tv_mode="blended_ebit",
            tv_pgm_weight=0.5,
            has_unfunded_pension=True,
            has_convertible_debt=True,
            has_restricted_cash_trap=True,
            sensitivity_col_param="terminal_growth",
        ),
        loss_making_base=True,
        convertible_target_itm=True,
    ),
    TaskBlueprint(
        slug="telecom_idc_full_stress",
        company_name="Atlas Fiber & Hyperscale REIT-OpCo",
        ticker_alias="AFHO",
        sector="Telecom & Data Centers",
        difficulty="frontier",
        description="Full-complexity integrated telecom & hyperscale data center operator combining 4 divisions (with GBP FX), restructuring normalization, half-year PP&E waterfall, step-change tax, 3-component WACC, June 30 mid-year stub, full EV bridge (pension, NCI, affiliates, restricted cash trap), out-of-the-money convertible bond test, and multi-tranche TSM.",
        features=FeatureConfig(
            revenue_mode="multi_segment",
            has_fx_segment=True,
            has_historical_normalization=True,
            da_mode="ppe_waterfall",
            capex_first_year_dep_factor=0.5,
            sbc_mode="add_back",
            tax_mode="step_change",
            discounting_convention="mid_year",
            stub_fraction=0.50,
            peer_beta_agg="median",
            has_preferred_equity=True,
            has_size_or_crp=True,
            tv_mode="blended_ebitda",
            tv_pgm_weight=0.5,
            has_unfunded_pension=True,
            has_equity_method_inv=True,
            has_nci=True,
            has_convertible_debt=True,
            has_restricted_cash_trap=True,
            sensitivity_col_param="exit_multiple",
        ),
        loss_making_base=False,
        convertible_target_itm=False,  # OTM convertible: tests that agent does NOT blindly convert!
    ),
]

_NAME_PREFIXES = [
    "Vertex", "Cobalt", "Orion", "Summit", "Cascade", "Beacon", "Pinnacle", "Harbor",
    "Silverline", "Vanguard", "Polaris", "Equinox", "Titan", "Keystone", "Redwood", "Granite",
]
_NAME_SUFFIXES = [
    "Holdings Inc.", "Industries Corp.", "Group plc", "Technologies Inc.",
    "Enterprises Inc.", "Systems Corp.", "Partners Inc.", "Solutions Ltd.",
]


def _make_procedural_blueprint(index: int, rng: random.Random) -> TaskBlueprint:
    """Procedurally generate an unlimited number of novel blueprints for scaling N > 12."""
    sectors = list(SECTOR_PROFILES.keys())
    sector = sectors[index % len(sectors)]
    tier: DifficultyTier = ["medium_hard", "hard", "frontier"][index % 3]
    prefix = _NAME_PREFIXES[(index * 7 + rng.randint(0, 5)) % len(_NAME_PREFIXES)]
    suffix = _NAME_SUFFIXES[(index * 3 + rng.randint(0, 5)) % len(_NAME_SUFFIXES)]
    sector_short = sector.split()[0]
    company_name = f"{prefix} {sector_short} {suffix}"
    ticker = (prefix[:2] + sector_short[:2]).upper()
    slug = f"{sector.lower().replace(' ', '_').replace('&', 'and')}_s{index + 1:02d}"

    is_hard = tier in ("hard", "frontier")
    is_frontier = tier == "frontier"
    rev_modes = ["multi_segment", "saas_drivers", "volume_price", "store_sssg"]
    if sector in ("Enterprise SaaS", "Cloud Infrastructure"):
        rev_mode = rng.choice(["saas_drivers", "multi_segment"])
    elif sector == "Specialty Retail":
        rev_mode = rng.choice(["store_sssg", "multi_segment"])
    else:
        rev_mode = rng.choice(["multi_segment", "volume_price"])

    loss_base = is_hard and rng.random() < 0.35
    tax_mode = "nol_80_cap" if loss_base else (rng.choice(["flat", "step_change"]) if is_hard else "flat")
    stub_frac = rng.choice([0.50, 0.25]) if is_frontier else (0.50 if (is_hard and rng.random() < 0.35) else 1.0)
    tv_mode = rng.choice(["pgm_only", "blended_ebitda", "blended_ebit"]) if is_hard else rng.choice(["pgm_only", "blended_ebitda"])
    tv_w = 1.0 if tv_mode == "pgm_only" else rng.choice([0.4, 0.5, 0.6])
    has_conv = is_frontier and rng.random() < 0.6

    feat = FeatureConfig(
        revenue_mode=rev_mode,  # type: ignore[arg-type]
        has_fx_segment=(is_hard and rng.random() < 0.55) if rev_mode == "multi_segment" else False,
        has_historical_normalization=rng.random() < (0.7 if is_hard else 0.3),
        da_mode="ppe_waterfall" if (is_hard or rng.random() < 0.5) else "pct_of_rev",
        capex_first_year_dep_factor=rng.choice([0.5, 1.0]),
        sbc_mode=rng.choice(["add_back", "real_expense"]),
        tax_mode=tax_mode,  # type: ignore[arg-type]
        discounting_convention="mid_year" if (is_hard or rng.random() < 0.5) else "end_of_year",
        stub_fraction=stub_frac,
        peer_beta_agg=rng.choice(["median", "mean"]),
        has_preferred_equity=is_frontier and rng.random() < 0.5,
        has_size_or_crp=is_hard and rng.random() < 0.6,
        tv_mode=tv_mode,  # type: ignore[arg-type]
        tv_pgm_weight=tv_w,
        has_unfunded_pension=is_frontier and rng.random() < 0.5,
        has_equity_method_inv=is_hard and rng.random() < 0.5,
        has_nci=is_hard and rng.random() < 0.5,
        has_restricted_cash_trap=True,
        has_convertible_debt=has_conv,
        sensitivity_col_param="exit_multiple" if (tv_mode != "pgm_only" and rng.random() < 0.5) else "terminal_growth",
    )
    return TaskBlueprint(
        slug=slug,
        company_name=company_name,
        ticker_alias=ticker,
        sector=sector,
        difficulty=tier,
        description=f"Procedurally synthesized {tier.replace('_', '-')} DCF modeling case in {sector}.",
        features=feat,
        loss_making_base=loss_base,
        convertible_target_itm=rng.random() < 0.65,
    )


def _valuation_date_for_stub(stub_fraction: float) -> str:
    if abs(stub_fraction - 1.0) < 1e-6:
        return "2024-12-31"
    if abs(stub_fraction - 0.5) < 1e-6:
        return "2025-06-30"
    if abs(stub_fraction - 0.25) < 1e-6:
        return "2025-09-30"
    return "2024-12-31"


def _make_peer_comps(sector: str, rng: random.Random) -> List[PeerComp]:
    sector_betas = {
        "Consumer Staples": (0.62, 0.85),
        "Enterprise SaaS": (1.12, 1.45),
        "Industrial Manufacturing": (1.05, 1.38),
        "Specialty Retail": (0.95, 1.25),
        "Semiconductors": (1.25, 1.62),
        "Medical Technology": (0.85, 1.15),
        "Cloud Infrastructure": (1.28, 1.65),
        "Biopharma": (0.82, 1.18),
        "Global E-Commerce": (1.15, 1.48),
        "Energy & Power Infrastructure": (0.68, 0.92),
        "Automotive Technology": (1.30, 1.72),
        "Telecom & Data Centers": (0.76, 1.05),
    }
    lo_b, hi_b = sector_betas.get(sector, (0.90, 1.25))
    n_peers = 5
    peers: List[PeerComp] = []
    prefixes = ["Alpha", "Beta", "Gamma", "Delta", "Omega"]
    for i in range(n_peers):
        mcap = round(rng.uniform(4500.0, 42000.0), 1)
        debt = round(mcap * rng.uniform(0.12, 0.65), 1)
        cash = round(mcap * rng.uniform(0.04, 0.18), 1)
        beta_e = round(rng.uniform(lo_b, hi_b), 2)
        tax_r = round(rng.choice([0.19, 0.21, 0.22, 0.23, 0.24, 0.25]), 2)
        peers.append(
            PeerComp(
                peer_name=f"{prefixes[i]} {sector.split()[0]} Corp.",
                ticker=f"P{i+1}{sector[:2].upper()}",
                equity_beta=beta_e,
                market_cap=mcap,
                total_debt=debt,
                cash=cash,
                tax_rate=tax_r,
            )
        )
    return peers


def generate_task_spec(
    task_index: int,
    base_seed: int = 42,
    *,
    allow_network: bool = True,
    cache_dir: Path = DEFAULT_CACHE_DIR,
) -> TaskSpec:
    """Generate one complete, mathematically well-conditioned TaskSpec."""
    task_seed = base_seed * 1009 + (task_index + 1) * 97
    rng = random.Random(task_seed)

    if task_index < len(CURATED_BLUEPRINTS):
        bp = CURATED_BLUEPRINTS[task_index]
        task_id = f"dcf_{task_index + 1:02d}_{bp.slug}"
    else:
        bp = _make_procedural_blueprint(task_index, rng)
        task_id = f"dcf_{task_index + 1:02d}_{bp.slug}"

    feat = bp.features
    profile = SECTOR_PROFILES[bp.sector]
    scale_jitter = rng.uniform(0.85, 1.20) if task_index >= len(CURATED_BLUEPRINTS) else 1.0
    anchor = extract_empirical_anchor(
        profile,
        rng,
        allow_network=allow_network,
        cache_dir=cache_dir,
        scale_jitter=scale_jitter,
    )

    rev24 = anchor.rev_3y_m[-1]
    ebitda_est = max(rev24 * 0.18, rev24 * (anchor.gross_margin - anchor.sga_pct - anchor.rd_pct))

    # ------------------------------------------------------------------
    # Capital structure & debt tranches (reconciled exactly with FY2024 BS)
    # ------------------------------------------------------------------
    total_debt_target = round(ebitda_est * rng.uniform(*profile.debt_to_ebitda_range), 1)
    st_debt = round(total_debt_target * rng.uniform(0.08, 0.14), 1)
    fin_lease = round(total_debt_target * rng.uniform(0.06, 0.12), 1)
    conv_debt = round(total_debt_target * rng.uniform(0.18, 0.26), 1) if feat.has_convertible_debt else 0.0
    lt_debt_rem = round(max(100.0, total_debt_target - st_debt - fin_lease - conv_debt), 1)
    tl_a = round(lt_debt_rem * 0.45, 1)
    sr_notes = round(lt_debt_rem - tl_a, 1)

    debt_tranches: List[DebtTranche] = [
        DebtTranche(
            tranche_name="Revolving Credit Facility & Short-Term Debt",
            principal=st_debt,
            coupon_rate=round(rng.uniform(0.052, 0.064), 4),
            market_ytm=round(rng.uniform(0.055, 0.068), 4),
            maturity_year=2026,
        ),
        DebtTranche(
            tranche_name="Senior Secured Term Loan A",
            principal=tl_a,
            coupon_rate=round(rng.uniform(0.054, 0.066), 4),
            market_ytm=round(rng.uniform(0.058, 0.070), 4),
            maturity_year=2028,
        ),
        DebtTranche(
            tranche_name="Senior Unsecured Notes",
            principal=sr_notes,
            coupon_rate=round(rng.uniform(0.058, 0.072), 4),
            market_ytm=round(rng.uniform(0.062, 0.078), 4),
            maturity_year=2031,
        ),
        DebtTranche(
            tranche_name="Finance Lease Obligations",
            principal=fin_lease,
            coupon_rate=round(rng.uniform(0.048, 0.060), 4),
            market_ytm=round(rng.uniform(0.052, 0.065), 4),
            maturity_year=2029,
        ),
    ]
    if feat.has_convertible_debt:
        debt_tranches.append(
            DebtTranche(
                tranche_name="Senior Convertible Notes (2030)",
                principal=conv_debt,
                coupon_rate=round(rng.uniform(0.015, 0.025), 4),
                market_ytm=round(rng.uniform(0.052, 0.065), 4),
                maturity_year=2030,
                is_convertible=True,
                conversion_price=50.0,  # Calibrated cleanly after preliminary EV solve!
            )
        )

    total_debt_exact = round(sum(d.principal for d in debt_tranches), 2)
    pretax_kd_approx = sum(d.principal * d.market_ytm for d in debt_tranches) / total_debt_exact

    pref_stock = round(rev24 * rng.uniform(0.04, 0.08), 1) if feat.has_preferred_equity else 0.0
    nci_val = round(rev24 * rng.uniform(0.02, 0.05), 1) if feat.has_nci else 0.0
    unfunded_pension = round(rev24 * rng.uniform(0.03, 0.06), 1) if feat.has_unfunded_pension else 0.0
    eq_method_inv = round(rev24 * rng.uniform(0.025, 0.065), 1) if feat.has_equity_method_inv else 0.0
    restricted_cash = round(rev24 * rng.uniform(0.015, 0.035), 1) if feat.has_restricted_cash_trap else 0.0

    hist_years = ["FY2022", "FY2023", "FY2024"]
    hist_is, hist_bs, hist_cf = build_reconciled_historical_statements(
        anchor=anchor,
        rng=rng,
        has_historical_normalization=feat.has_historical_normalization,
        loss_making_base=bp.loss_making_base,
        total_debt_fy24=total_debt_exact,
        short_term_debt_fy24=st_debt,
        finance_leases_fy24=fin_lease,
        convertible_carrying_fy24=conv_debt,
        preferred_stock_fy24=pref_stock,
        nci_fy24=nci_val,
        unfunded_pension_fy24=unfunded_pension,
        equity_method_inv_fy24=eq_method_inv,
        restricted_cash_fy24=restricted_cash,
        pretax_kd_approx=pretax_kd_approx,
        hist_years=hist_years,
    )

    # ------------------------------------------------------------------
    # Revenue build (strictly reconciled to FY2022-FY2024 historical revenues)
    # ------------------------------------------------------------------
    fx_curve: Optional[FXCurve] = None
    if feat.has_fx_segment:
        fx_ccy = "GBP" if "telecom" in bp.slug else "EUR"
        base_fx = 1.26 if fx_ccy == "GBP" else 1.08
        fx_curve = FXCurve(
            foreign_currency=fx_ccy,
            hist_usd_per_fx=[round(base_fx - 0.02, 3), round(base_fx - 0.01, 3), round(base_fx, 3)],
            forecast_usd_per_fx=[
                round(base_fx + 0.01 * (t + 1), 3) if (task_index % 2 == 0) else round(base_fx - 0.01 * (t + 1), 3)
                for t in range(5)
            ],
        )

    segments: Optional[List[SegmentForecast]] = None
    drivers: Optional[DriverForecast] = None

    # Base growth cadence (higher for loss-making growth cos)
    if bp.loss_making_base:
        base_g = [0.24, 0.20, 0.16, 0.13, 0.10]
    elif bp.difficulty == "frontier":
        base_g = [0.11, 0.095, 0.085, 0.070, 0.060]
    else:
        base_g = [0.09, 0.08, 0.07, 0.06, 0.05]

    if feat.revenue_mode == "multi_segment":
        n_seg = 4 if "telecom" in bp.slug else 3
        seg_weights = [0.46, 0.34, 0.20] if n_seg == 3 else [0.38, 0.27, 0.20, 0.15]
        seg_names_pool = {
            "Consumer Staples": ["Fabric & Home Care", "Health & Beauty", "Nutrition & Essentials"],
            "Semiconductors": ["Etch & Deposition", "Metrology & Inspection", "Global Services"],
            "Medical Technology": ["Orthopedic Implants", "Neurotechnology & Spine", "EMEA MedTech"],
            "Biopharma": ["Oncology Portfolio", "Immunology Portfolio", "Rare Disease & Royalties"],
            "Global E-Commerce": ["North America Marketplace", "Cloud & Advertising Services", "Europe Commerce"],
            "Automotive Technology": ["Autonomous Drive Systems", "Powertrain & Battery", "Europe Mobility"],
            "Telecom & Data Centers": ["Macro Towers US", "Hyperscale Data Centers", "Fiber Backhaul", "UK & EMEA Towers"],
        }
        names = seg_names_pool.get(bp.sector, [f"Division {i+1}" for i in range(n_seg)])
        segments = []
        base_gm = hist_is[-1].gross_profit / hist_is[-1].revenue

        # Compute exact historical USD split summing cleanly to hist_is[i].revenue
        seg_gm_offsets = [-0.04, 0.03, 0.02, 0.01][:n_seg]
        for s_idx in range(n_seg):
            is_fx_seg = feat.has_fx_segment and (s_idx == n_seg - 1)
            ccy = fx_curve.foreign_currency if (is_fx_seg and fx_curve) else "USD"
            hist_local = []
            for y_i in range(3):
                usd_share = hist_is[y_i].revenue * seg_weights[s_idx]
                if is_fx_seg and fx_curve:
                    hist_local.append(round(usd_share / fx_curve.hist_usd_per_fx[y_i], 2))
                else:
                    hist_local.append(round(usd_share, 2))
            g_shift = (-0.015 + 0.015 * s_idx)
            f_growth = [round(max(0.02, g + g_shift + rng.uniform(-0.005, 0.005)), 4) for g in base_g]
            gm_start = max(0.20, min(0.88, base_gm + seg_gm_offsets[s_idx]))
            gm_step = 0.004 if bp.loss_making_base else 0.002
            f_gm = [round(min(0.89, gm_start + gm_step * (t + 1)), 4) for t in range(5)]
            h_gm = [round(gm_start, 4)] * 3
            segments.append(
                SegmentForecast(
                    name=names[s_idx],
                    currency=ccy,
                    hist_revenue_local=hist_local,
                    forecast_growth_local=f_growth,
                    forecast_gm=f_gm,
                    hist_gm=h_gm,
                )
            )
    else:
        # Driver-based revenue modes (saas_drivers, volume_price, store_sssg)
        fx_sec_seg: Optional[SegmentForecast] = None
        core_rev24 = hist_is[-1].revenue
        base_gm = hist_is[-1].gross_profit / hist_is[-1].revenue
        gm_step = 0.006 if bp.loss_making_base else 0.003
        f_gm = [round(min(0.89, base_gm + gm_step * (t + 1)), 4) for t in range(5)]

        if feat.has_fx_segment and fx_curve is not None:
            fx_share = 0.22
            core_rev24 = round(hist_is[-1].revenue * (1.0 - fx_share), 2)
            fx_hist_local = [
                round(hist_is[y_i].revenue * fx_share / fx_curve.hist_usd_per_fx[y_i], 2)
                for y_i in range(3)
            ]
            fx_sec_seg = SegmentForecast(
                name="International Operations (FX)",
                currency=fx_curve.foreign_currency,
                hist_revenue_local=fx_hist_local,
                forecast_growth_local=[round(g + 0.01, 4) for g in base_g],
                forecast_gm=[round(max(0.25, base_gm - 0.02 + 0.002 * (t + 1)), 4) for t in range(5)],
                hist_gm=[round(max(0.25, base_gm - 0.02), 4)] * 3,
            )

        if feat.revenue_mode == "saas_drivers":
            base_arpu = round(rng.uniform(42000.0, 68000.0), 0)
            base_cust_k = round(core_rev24 * 1000.0 / base_arpu, 2)
            nrr = [1.14, 1.12, 1.10, 1.08, 1.06] if bp.loss_making_base else [1.09, 1.08, 1.07, 1.06, 1.05]
            new_cust_k = [round(base_cust_k * (0.11 - 0.01 * t), 2) for t in range(5)]
            new_arpu = [round(base_arpu * (1.0 + 0.025 * (t + 1)), 0) for t in range(5)]
            drivers = DriverForecast(
                mode="saas_drivers",
                base_customers_k=base_cust_k,
                annual_new_customers_k=new_cust_k,
                annual_nrr=nrr,
                new_customer_arpu_usd=new_arpu,
                forecast_gm=f_gm,
                fx_secondary_segment=fx_sec_seg,
            )
        elif feat.revenue_mode == "volume_price":
            base_asp = round(rng.uniform(68.0, 145.0), 2)
            base_vol = round(core_rev24 / base_asp, 2)
            vol_g = [round(g * 0.65, 4) for g in base_g]
            asp_g = [round(g * 0.35, 4) for g in base_g]
            drivers = DriverForecast(
                mode="volume_price",
                base_volume_m=base_vol,
                volume_growth=vol_g,
                base_asp_usd=base_asp,
                asp_growth=asp_g,
                forecast_gm=f_gm,
                fx_secondary_segment=fx_sec_seg,
            )
        elif feat.revenue_mode == "store_sssg":
            base_stores = int(round(rng.uniform(650, 1150) / 10.0) * 10)
            base_rps = round(core_rev24 / base_stores, 4)
            net_new = [45, 48, 50, 42, 35]
            sssg = [0.042, 0.038, 0.034, 0.030, 0.026]
            drivers = DriverForecast(
                mode="store_sssg",
                base_ending_stores=base_stores,
                net_new_stores=net_new,
                base_rev_per_store_m=base_rps,
                sssg_rates=sssg,
                forecast_gm=f_gm,
                fx_secondary_segment=fx_sec_seg,
            )

    # ------------------------------------------------------------------
    # OpEx, D&A Waterfall, CapEx, NWC & Tax/NOL Assumptions
    # ------------------------------------------------------------------
    # Normalized FY2024 OpEx % (excluding one-time restructuring!)
    sga24_norm_pct = (hist_is[-1].sga_reported - hist_is[-1].one_time_restructuring) / hist_is[-1].revenue
    rd24_pct = hist_is[-1].rd_reported / hist_is[-1].revenue

    if bp.loss_making_base:
        # Realistic operating leverage trajectory: Year 1 negative EBIT, Year 2 near break-even/positive, Years 3-5 strong positive EBIT
        sga_pct = [
            round(max(0.10, sga24_norm_pct - 0.008 - 0.034 * t), 4) for t in range(5)
        ]
        rd_pct = [
            round(max(0.06, rd24_pct - 0.005 - 0.020 * t), 4) for t in range(5)
        ]
    else:
        sga_pct = [round(max(0.07, sga24_norm_pct - 0.003 * (t + 1)), 4) for t in range(5)]
        rd_pct = [round(max(0.005, rd24_pct - 0.001 * t), 4) for t in range(5)]

    sbc_pct = [round(max(0.005, anchor.sbc_pct - 0.003 * t), 4) for t in range(5)]
    capex_pct = [round(max(0.022, anchor.capex_pct - 0.002 * t), 4) for t in range(5)]

    da_pct_list: Optional[List[float]] = None
    existing_da_sched: Optional[List[float]] = None
    useful_life: Optional[int] = None
    if feat.da_mode == "pct_of_rev":
        da_pct_list = [round(anchor.da_pct, 4) for _ in range(5)]
    else:
        # Existing PP&E depreciation runs off linearly over 5 years
        da24 = hist_is[-1].da
        existing_da_sched = [
            round(da24 * factor, 2) for factor in [0.92, 0.80, 0.68, 0.56, 0.44]
        ]
        useful_life = rng.choice([7, 8, 10])

    # Granular NWC assumptions anchored on FY2024 actuals
    bs24 = hist_bs[-1]
    cogs24 = hist_is[-1].cogs
    opex24_norm = (hist_is[-1].sga_reported - hist_is[-1].one_time_restructuring) + hist_is[-1].rd_reported
    dso24 = round(bs24.accounts_receivable / hist_is[-1].revenue * 365.0, 1)
    dio24 = round(bs24.inventory / cogs24 * 365.0, 1) if bs24.inventory > 0 else 0.0
    dpo24 = round(bs24.accounts_payable / cogs24 * 365.0, 1)
    prepaid24_pct = round(bs24.prepaid_and_other_ca / hist_is[-1].revenue, 4)
    defrev24_pct = round(bs24.deferred_revenue / hist_is[-1].revenue, 4)
    accrued24_pct = round(bs24.accrued_expenses / opex24_norm, 4)

    dso_days = [round(max(5.0, dso24 - 0.5 * t), 1) for t in range(5)]
    dio_days = [0.0] * 5 if dio24 == 0.0 else [round(max(10.0, dio24 - 0.8 * t), 1) for t in range(5)]
    dpo_days = [round(dpo24 + 0.5 * t, 1) for t in range(5)]
    prepaid_pct = [prepaid24_pct] * 5
    defrev_pct = [round(defrev24_pct + 0.002 * t, 4) for t in range(5)]
    accrued_pct = [accrued24_pct] * 5

    # Tax schedule & NOL
    marg_tax = round(rng.choice([0.21, 0.22, 0.24, 0.25]), 2)
    if feat.tax_mode == "step_change":
        low_tax = round(marg_tax - 0.06, 2)
        tax_rates = [low_tax, low_tax, marg_tax, marg_tax, marg_tax]
    else:
        tax_rates = [marg_tax] * 5

    beg_nol = round(rev24 * rng.uniform(0.12, 0.22), 1) if feat.tax_mode == "nol_80_cap" else 0.0

    operating = OperatingAssumptions(
        segments=segments,
        drivers=drivers,
        fx_curve=fx_curve,
        sga_pct_rev=sga_pct,
        rd_pct_rev=rd_pct,
        sbc_pct_rev=sbc_pct,
        capex_pct_rev=capex_pct,
        da_pct_rev=da_pct_list,
        existing_ppe_da_schedule=existing_da_sched,
        new_capex_useful_life_years=useful_life,
        dso_days=dso_days,
        dio_days=dio_days,
        prepaid_pct_rev=prepaid_pct,
        dpo_days=dpo_days,
        deferred_rev_pct_rev=defrev_pct,
        accrued_pct_opex=accrued_pct,
        tax_rates=tax_rates,
        beginning_nol_balance=beg_nol,
        nol_utilization_cap=0.80,
    )

    # ------------------------------------------------------------------
    # WACC, Terminal Value & Calibration of Shares / Strikes / Convertible
    # ------------------------------------------------------------------
    peers = _make_peer_comps(bp.sector, rng)
    rf = round(rng.uniform(0.039, 0.045), 4)
    erp = round(rng.uniform(0.050, 0.058), 4)
    size_prem = round(rng.uniform(0.006, 0.012), 4) if feat.has_size_or_crp else 0.0
    crp = round(rng.uniform(0.004, 0.009), 4) if (feat.has_size_or_crp and feat.has_fx_segment) else 0.0

    if feat.has_preferred_equity:
        w_p = round(rng.uniform(0.05, 0.10), 2)
        w_d = round(rng.uniform(0.22, 0.34), 2)
        w_e = round(1.0 - w_d - w_p, 2)
        k_p = round(rng.uniform(0.068, 0.082), 4)
    else:
        w_p = 0.0
        w_d = round(rng.uniform(0.18, 0.35), 2)
        w_e = round(1.0 - w_d, 2)
        k_p = 0.0

    term_g = round(rng.choice([0.0225, 0.0250, 0.0275, 0.0300]), 4)
    exit_mult = (
        round(rng.uniform(11.5, 16.5), 1)
        if feat.tv_mode == "blended_ebit"
        else round(rng.uniform(9.5, 14.5), 1)
    )
    if feat.sensitivity_col_param == "terminal_growth":
        sens_col = [round(term_g + off, 4) for off in (-0.0050, -0.0025, 0.0, 0.0025, 0.0050)]
    else:
        sens_col = [round(exit_mult + off, 2) for off in (-1.0, -0.5, 0.0, 0.5, 1.0)]

    # Preliminary pass to calibrate basic share count, option strikes & convertible conversion price
    prelim_cap = WACCAndCapitalAssumptions(
        risk_free_rate=rf,
        equity_risk_premium=erp,
        size_premium=size_prem,
        country_risk_premium=crp,
        target_equity_weight=w_e,
        target_debt_weight=w_d,
        target_preferred_weight=w_p,
        preferred_cost_of_capital=k_p,
        marginal_tax_rate=marg_tax,
        peers=peers,
        debt_tranches=debt_tranches,
        basic_shares_m=100.0,
        rsu_shares_m=2.0,
        option_tranches=[],
        terminal_growth_rate=term_g,
        exit_multiple=exit_mult,
        sens_col_values=sens_col,
    )
    company = CompanyProfile(
        company_name=bp.company_name,
        ticker_alias=bp.ticker_alias,
        sector=bp.sector,
        description=bp.description,
        valuation_date=_valuation_date_for_stub(feat.stub_fraction),
        source_provenance=anchor.source_provenance,
        source_cik=anchor.source_cik,
        source_fiscal_years=anchor.source_fiscal_years,
    )
    prelim_spec = TaskSpec(
        task_id=task_id,
        seed=task_seed,
        difficulty=bp.difficulty,
        company=company,
        features=feat,
        hist_income=hist_is,
        hist_balance=hist_bs,
        hist_cashflow=hist_cf,
        operating=operating,
        capital=prelim_cap,
    )
    prelim_gt = solve_dcf(prelim_spec)

    # Ensure well-conditioned positive equity value & healthy WACC - g spread
    assert prelim_gt.wacc - term_g >= 0.025, f"WACC-g too narrow for {task_id}: {prelim_gt.wacc} vs {term_g}"
    assert prelim_gt.equity_value > 500.0, f"Equity value too small for {task_id}: {prelim_gt.equity_value}"

    # Calibrate share count so implied share price falls in a clean $45 - $160 range
    target_price = rng.uniform(52.0, 148.0)
    basic_shares = round(prelim_gt.equity_value / target_price, 1)
    rsu_shares = round(basic_shares * rng.uniform(0.015, 0.028), 2)
    est_price = prelim_gt.equity_value / (basic_shares + rsu_shares)

    # Calibrate convertible conversion price cleanly ITM or OTM
    if feat.has_convertible_debt:
        for d in debt_tranches:
            if d.is_convertible:
                if bp.convertible_target_itm:
                    d.conversion_price = round(est_price * 0.66, 2)
                else:
                    d.conversion_price = round(est_price * 1.48, 2)

    # 3 option tranches: 2 clearly ITM, 1 clearly OTM (tests proper ITM/OTM filtering!)
    option_tranches = [
        OptionTranche(
            tranche_name="Tranche A (2020 Grant)",
            shares_m=round(basic_shares * rng.uniform(0.018, 0.026), 2),
            strike_price=round(est_price * 0.48, 2),
        ),
        OptionTranche(
            tranche_name="Tranche B (2022 Grant)",
            shares_m=round(basic_shares * rng.uniform(0.015, 0.024), 2),
            strike_price=round(est_price * 0.72, 2),
        ),
        OptionTranche(
            tranche_name="Tranche C (2024 Grant)",
            shares_m=round(basic_shares * rng.uniform(0.014, 0.022), 2),
            strike_price=round(est_price * 1.42, 2),
        ),
    ]

    final_cap = prelim_cap.model_copy(
        update={
            "basic_shares_m": basic_shares,
            "rsu_shares_m": rsu_shares,
            "option_tranches": option_tranches,
            "debt_tranches": debt_tranches,
        }
    )
    final_spec = prelim_spec.model_copy(update={"capital": final_cap})

    # Final invariant verification
    final_gt = solve_dcf(final_spec)
    assert final_gt.implied_share_price > 15.0, f"Share price too low: {final_gt.implied_share_price}"
    if feat.tax_mode == "nol_80_cap":
        assert final_gt.ebit[0] < 0, f"NOL task {task_id} should have negative Y1 EBIT, got {final_gt.ebit[0]}"
        assert sum(final_gt.nol_used) > 0, f"NOL task {task_id} should utilize NOLs in forecast!"
    if feat.has_convertible_debt:
        assert final_gt.convertible_converted == bp.convertible_target_itm, (
            f"Convertible ITM calibration mismatch on {task_id}: "
            f"expected {bp.convertible_target_itm}, got {final_gt.convertible_converted}"
        )

    return final_spec
