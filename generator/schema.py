"""Pydantic schemas for DCFEval task specs, raw inputs, and ground truth.

All financial amounts are in USD millions unless otherwise noted (per-share in USD,
share counts in millions, rates/margins as decimals e.g. 0.21 for 21%).
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


DifficultyTier = Literal["medium_hard", "hard", "frontier"]
RevenueMode = Literal["multi_segment", "saas_drivers", "volume_price", "store_sssg"]
DAMode = Literal["pct_of_rev", "ppe_waterfall"]
SBCMode = Literal["add_back", "real_expense"]
TaxMode = Literal["flat", "step_change", "nol_80_cap"]
DiscountingConvention = Literal["end_of_year", "mid_year"]
TVMode = Literal["pgm_only", "blended_ebitda", "blended_ebit"]
PeerBetaAgg = Literal["median", "mean"]
SensitivityColParam = Literal["terminal_growth", "exit_multiple"]


class FeatureConfig(BaseModel):
    revenue_mode: RevenueMode
    has_fx_segment: bool = False
    has_historical_normalization: bool = False
    da_mode: DAMode = "pct_of_rev"
    capex_first_year_dep_factor: float = 1.0  # 1.0 = full year, 0.5 = half year
    sbc_mode: SBCMode = "add_back"
    tax_mode: TaxMode = "flat"
    discounting_convention: DiscountingConvention = "end_of_year"
    stub_fraction: float = 1.0  # 1.0 = Dec 31, 0.5 = Jun 30, 0.25 = Sep 30
    peer_beta_agg: PeerBetaAgg = "median"
    has_preferred_equity: bool = False
    has_size_or_crp: bool = False
    tv_mode: TVMode = "pgm_only"
    tv_pgm_weight: float = 1.0
    has_unfunded_pension: bool = False
    has_equity_method_inv: bool = False
    has_nci: bool = False
    has_restricted_cash_trap: bool = True
    has_convertible_debt: bool = False
    sensitivity_col_param: SensitivityColParam = "terminal_growth"


class CompanyProfile(BaseModel):
    company_name: str
    ticker_alias: str
    sector: str
    description: str
    reporting_currency: str = "USD"
    unit_label: str = "USD millions"
    historical_years: List[str] = Field(default_factory=lambda: ["FY2022", "FY2023", "FY2024"])
    forecast_years: List[str] = Field(
        default_factory=lambda: ["FY2025E", "FY2026E", "FY2027E", "FY2028E", "FY2029E"]
    )
    valuation_date: str = "2024-12-31"
    source_provenance: str = "sec_edgar_xbrl"
    source_cik: Optional[str] = None
    source_fiscal_years: Optional[List[int]] = None


class HistoricalIncomeRow(BaseModel):
    year: str
    revenue: float
    cogs: float  # Excludes D&A
    gross_profit: float
    sga_reported: float  # Includes SBC and (if applicable) one-time restructuring
    rd_reported: float  # Includes SBC
    one_time_restructuring: float = 0.0  # Embedded inside sga_reported when > 0
    sbc_memo: float = 0.0  # Embedded inside sga_reported + rd_reported
    ebitda_reported: float
    da: float
    ebit_reported: float
    interest_expense: float
    ebt: float
    income_tax: float
    net_income: float


class HistoricalBalanceRow(BaseModel):
    year: str
    cash_and_equivalents: float
    marketable_securities: float
    restricted_cash: float  # Trap item: non-operating, excluded from EV bridge cash!
    accounts_receivable: float
    inventory: float
    prepaid_and_other_ca: float
    total_current_assets: float
    net_ppe: float
    equity_method_investments: float
    goodwill_and_intangibles: float
    other_noncurrent_assets: float
    total_assets: float

    accounts_payable: float
    deferred_revenue: float
    accrued_expenses: float
    short_term_debt_and_cpltd: float  # Trap item: excluded from Operating NWC, included in Debt!
    total_current_liabilities: float
    long_term_debt: float
    finance_lease_liabilities: float
    convertible_notes_carrying: float
    unfunded_pension_liability: float
    other_noncurrent_liabilities: float
    total_liabilities: float

    preferred_stock: float
    common_equity: float
    non_controlling_interest: float
    total_equity: float


class HistoricalCashFlowRow(BaseModel):
    year: str
    net_income: float
    da: float
    sbc: float
    change_in_nwc: float
    other_operating_cf: float
    cfo: float
    capex: float  # Positive number representing cash outflow
    other_investing_cf: float
    cfi: float
    debt_issuance_net: float
    dividends_and_buybacks: float
    cff: float
    net_change_in_cash: float


class SegmentForecast(BaseModel):
    name: str
    currency: str = "USD"  # e.g. "USD" or "EUR"
    hist_revenue_local: List[float]  # 3 historical years in local currency
    forecast_growth_local: List[float]  # 5 forecast years growth rates
    forecast_gm: List[float]  # 5 forecast years gross margin (excluding D&A)
    hist_gm: List[float]  # 3 historical years gross margin (excluding D&A)


class DriverForecast(BaseModel):
    """Driver-based revenue model inputs (SaaS, Volume*Price, or Store*SSSG)."""
    mode: Literal["saas_drivers", "volume_price", "store_sssg"]
    # SaaS fields (in thousands of customers, USD annual ARPU -> revenue in $M = cust_k * arpu / 1000)
    base_customers_k: Optional[float] = None
    annual_new_customers_k: Optional[List[float]] = None
    annual_nrr: Optional[List[float]] = None  # Net Revenue Retention applied to prior-year ARR base
    new_customer_arpu_usd: Optional[List[float]] = None
    # Volume * Price fields (volume in millions of units, ASP in USD -> revenue in $M)
    base_volume_m: Optional[float] = None
    volume_growth: Optional[List[float]] = None
    base_asp_usd: Optional[float] = None
    asp_growth: Optional[List[float]] = None
    # Store * SSSG fields (avg_stores = (beg + end)/2, rev_per_store in $M)
    base_ending_stores: Optional[int] = None
    net_new_stores: Optional[List[int]] = None
    base_rev_per_store_m: Optional[float] = None
    sssg_rates: Optional[List[float]] = None
    # Consolidated gross margin schedule (excl. D&A) for driver modes
    forecast_gm: List[float]
    # Optional secondary/international FX segment added on top of driver core revenue
    fx_secondary_segment: Optional[SegmentForecast] = None


class FXCurve(BaseModel):
    foreign_currency: str  # e.g., "EUR" or "GBP"
    hist_usd_per_fx: List[float]  # 3 historical years
    forecast_usd_per_fx: List[float]  # 5 forecast years


class OperatingAssumptions(BaseModel):
    segments: Optional[List[SegmentForecast]] = None
    drivers: Optional[DriverForecast] = None
    fx_curve: Optional[FXCurve] = None
    # OpEx assumptions (% of consolidated revenue, ALREADY including SBC, EXCLUDING D&A)
    sga_pct_rev: List[float]
    rd_pct_rev: List[float]
    sbc_pct_rev: List[float]  # Memo inside OpEx; added back to UFCF iff sbc_mode == "add_back"
    # D&A & CapEx
    capex_pct_rev: List[float]
    da_pct_rev: Optional[List[float]] = None  # Used when da_mode == "pct_of_rev"
    existing_ppe_da_schedule: Optional[List[float]] = None  # Used when da_mode == "ppe_waterfall"
    new_capex_useful_life_years: Optional[int] = None  # Used when da_mode == "ppe_waterfall"
    # Working capital drivers
    dso_days: List[float]
    dio_days: List[float]
    prepaid_pct_rev: List[float]
    dpo_days: List[float]
    deferred_rev_pct_rev: List[float]
    accrued_pct_opex: List[float]  # % of (SG&A + R&D)
    # Taxes & NOL
    tax_rates: List[float]  # 5 years statutory/effective rate applied to taxable EBIT
    beginning_nol_balance: float = 0.0
    nol_utilization_cap: float = 0.80


class PeerComp(BaseModel):
    peer_name: str
    ticker: str
    equity_beta: float
    market_cap: float
    total_debt: float
    cash: float
    tax_rate: float


class DebtTranche(BaseModel):
    tranche_name: str
    principal: float  # Face / carrying amount in USD millions
    coupon_rate: float
    market_ytm: float  # Used for weighted average pre-tax Kd
    maturity_year: int
    is_convertible: bool = False
    conversion_price: Optional[float] = None


class OptionTranche(BaseModel):
    tranche_name: str
    shares_m: float  # Millions of options
    strike_price: float  # USD per share


class WACCAndCapitalAssumptions(BaseModel):
    risk_free_rate: float
    equity_risk_premium: float
    size_premium: float = 0.0
    country_risk_premium: float = 0.0
    target_equity_weight: float
    target_debt_weight: float
    target_preferred_weight: float = 0.0
    preferred_cost_of_capital: float = 0.0
    marginal_tax_rate: float  # Used for Hamada re-levering, after-tax Kd, and after-tax pension
    peers: List[PeerComp]
    debt_tranches: List[DebtTranche]
    # Equity bridge & shares
    basic_shares_m: float
    rsu_shares_m: float
    option_tranches: List[OptionTranche]
    # Terminal value
    terminal_growth_rate: float
    exit_multiple: float  # EV/EBITDA or EV/EBIT depending on tv_mode
    # Sensitivity axes (5 values each, center index 2 = base case)
    sens_wacc_offsets: List[float] = Field(
        default_factory=lambda: [-0.010, -0.005, 0.0, 0.005, 0.010]
    )
    sens_col_values: List[float]


class TaskSpec(BaseModel):
    task_id: str
    seed: int
    difficulty: DifficultyTier
    company: CompanyProfile
    features: FeatureConfig
    hist_income: List[HistoricalIncomeRow]
    hist_balance: List[HistoricalBalanceRow]
    hist_cashflow: List[HistoricalCashFlowRow]
    operating: OperatingAssumptions
    capital: WACCAndCapitalAssumptions


class GroundTruth(BaseModel):
    task_id: str
    difficulty: DifficultyTier
    summary_sheet: str = "Summary"
    # Key WACC metrics
    peer_unlevered_beta: float
    relevered_beta: float
    cost_of_equity: float
    pretax_cost_of_debt: float
    aftertax_cost_of_debt: float
    wacc: float
    # 5-year projections (lists of length 5: FY2025E..FY2029E)
    revenue: List[float]
    gross_profit: List[float]
    ebitda: List[float]
    da: List[float]
    ebit: List[float]
    nol_used: List[float]
    nol_ending: List[float]
    cash_taxes: List[float]
    nopat: List[float]
    sbc: List[float]
    capex: List[float]
    nwc_base_fy2024: float
    nwc: List[float]
    delta_nwc: List[float]
    ufcf_full_year: List[float]
    ufcf_discounted_cf: List[float]  # Year 1 scaled by stub_fraction; Years 2..5 full year
    discount_periods: List[float]
    pv_ufcf_by_year: List[float]
    # Valuation summary
    sum_pv_ufcf: float
    tv_pgm: float
    tv_exit_multiple: float
    tv_blended: float
    tv_discount_period: float
    pv_tv: float
    enterprise_value: float
    # Equity bridge & dilution
    unrestricted_cash_and_ms: float
    equity_method_investments: float
    total_debt_in_bridge: float
    preferred_stock: float
    non_controlling_interest: float
    aftertax_unfunded_pension: float
    convertible_converted: bool
    equity_value: float
    diluted_shares_m: float
    implied_share_price: float
    # 5x5 sensitivity grid of implied share price (rows = WACC, cols = terminal_growth or exit_multiple)
    sensitivity_grid: List[List[float]]
    # Canonical Summary sheet cell mapping: cell_ref -> {"key": ..., "block": ..., "value": float, "is_rate": bool}
    cell_map: Dict[str, Dict[str, object]]
