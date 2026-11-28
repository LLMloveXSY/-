"""Programmatic institutional-grade, 100%-formula-driven reference.xlsx builder.

Constructs a multi-sheet workbook from a TaskSpec using only classic Excel functions
(SUM, SUMPRODUCT, AVERAGE, MEDIAN, MIN, MAX, IF) so LibreOffice Calc and Microsoft
Excel evaluate every single cell deterministically with zero circular references.

Sheets produced:
  1. Summary              (Canonical auditable KPI & 5x5 dynamic sensitivity output)
  2. Assumptions          (Clean blue-font inputs for all modeling drivers)
  3. Historical           (3-year historical IS, BS, CFS raw figures)
  4. Revenue_Build        (Segment / FX / Driver revenue & gross profit model)
  5. Operating_and_NWC    (OpEx, PP&E waterfall, NOL 80% cap, NOPAT, Granular NWC)
  6. WACC_and_DCF         (Peer Hamada Beta, Multi-tranche Kd, WACC, UFCF, TV, EV)
  7. Bridge_and_Dilution  (EV->Equity bridge, circular-free TSM & If-Converted MIN)
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from generator.schema import TaskSpec


# Clean institutional financial styling
FONT_TITLE = Font(name="Calibri", size=14, bold=True, color="1B365D")
FONT_SECTION = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
FONT_HEADER = Font(name="Calibri", size=10, bold=True, color="1B365D")
FONT_INPUT = Font(name="Calibri", size=10, color="0000FF")
FONT_FORMULA = Font(name="Calibri", size=10, color="000000")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="000000")
FONT_LINK = Font(name="Calibri", size=10, color="008000")

FILL_NAVY = PatternFill("solid", fgColor="1B365D")
FILL_SUBHEADER = PatternFill("solid", fgColor="D9E2F3")
FILL_HIGHLIGHT = PatternFill("solid", fgColor="EDF2F8")
FILL_TOTAL = PatternFill("solid", fgColor="F2F2F2")

THIN_BORDER = Border(
    bottom=Side(style="thin", color="BFBFBF"),
)
TOTAL_BORDER = Border(
    top=Side(style="thin", color="1B365D"),
    bottom=Side(style="double", color="1B365D"),
)

FMT_CURR = "#,##0.00;(#,##0.00);\"-\""
FMT_PRICE = "$#,##0.00;($#,##0.00);\"-\""
FMT_PCT = "0.00%"
FMT_MULT = "0.00\"x\""
FMT_NUM = "#,##0.00"
FMT_INT = "#,##0"


def _style_section_bar(ws, row: int, title: str, max_col: int = 7) -> None:
    ws.cell(row=row, column=1, value=title)
    for c in range(1, max_col + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = FILL_NAVY
        cell.font = FONT_SECTION


def _set_col_widths(ws, widths: Dict[int, float]) -> None:
    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width


def build_reference_workbook(spec: TaskSpec, output_path: Path) -> Path:
    """Build a complete, 100%-formula-driven reference DCF workbook."""
    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_assump = wb.create_sheet("Assumptions")
    ws_hist = wb.create_sheet("Historical")
    ws_rev = wb.create_sheet("Revenue_Build")
    ws_op = wb.create_sheet("Operating_and_NWC")
    ws_wacc = wb.create_sheet("WACC_and_DCF")
    ws_bridge = wb.create_sheet("Bridge_and_Dilution")

    feat = spec.features
    op = spec.operating
    cap = spec.capital
    h_years = spec.company.historical_years
    f_years = spec.company.forecast_years

    # ==========================================================================
    # SHEET 3: Historical (3-year IS, BS, CFS raw figures)
    # ==========================================================================
    ws_hist["A1"] = f"{spec.company.company_name} ({spec.company.ticker_alias}) - Historical Financial Statements"
    ws_hist["A1"].font = FONT_TITLE

    _style_section_bar(ws_hist, 3, "Income Statement (USD millions)", 4)
    for i, yr in enumerate(h_years):
        c = ws_hist.cell(row=4, column=2 + i, value=yr)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER

    is_fields = [
        ("Revenue", "revenue"),
        ("COGS (excl. D&A)", "cogs"),
        ("Gross Profit", "gross_profit"),
        ("SG&A (Reported, incl. SBC & Restructuring)", "sga_reported"),
        ("R&D (Reported, incl. SBC)", "rd_reported"),
        ("One-Time Restructuring (Memo inside SG&A)", "one_time_restructuring"),
        ("Stock-Based Compensation (Memo inside OpEx)", "sbc_memo"),
        ("EBITDA (Reported)", "ebitda_reported"),
        ("D&A", "da"),
        ("EBIT (Reported)", "ebit_reported"),
        ("Interest Expense", "interest_expense"),
        ("EBT", "ebt"),
        ("Income Tax", "income_tax"),
        ("Net Income", "net_income"),
    ]
    hist_is_row_map: Dict[str, int] = {}
    for idx, (label, attr) in enumerate(is_fields):
        r = 5 + idx
        hist_is_row_map[attr] = r
        ws_hist.cell(row=r, column=1, value=label).font = FONT_FORMULA
        for j, hrow in enumerate(spec.hist_income):
            cell = ws_hist.cell(row=r, column=2 + j, value=getattr(hrow, attr))
            cell.font = FONT_INPUT
            cell.number_format = FMT_CURR

    _style_section_bar(ws_hist, 21, "Balance Sheet (USD millions)", 4)
    for i, yr in enumerate(h_years):
        c = ws_hist.cell(row=22, column=2 + i, value=yr)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER

    bs_fields = [
        ("Cash & Cash Equivalents", "cash_and_equivalents"),
        ("Marketable Securities", "marketable_securities"),
        ("Restricted Cash (Non-Operating)", "restricted_cash"),
        ("Accounts Receivable", "accounts_receivable"),
        ("Inventory", "inventory"),
        ("Prepaid & Other Current Assets", "prepaid_and_other_ca"),
        ("Total Current Assets", "total_current_assets"),
        ("Net PP&E", "net_ppe"),
        ("Equity Method Investments", "equity_method_investments"),
        ("Goodwill & Intangibles", "goodwill_and_intangibles"),
        ("Other Non-Current Assets", "other_noncurrent_assets"),
        ("Total Assets", "total_assets"),
        ("Accounts Payable", "accounts_payable"),
        ("Deferred Revenue", "deferred_revenue"),
        ("Accrued Expenses", "accrued_expenses"),
        ("Short-Term Debt & Current Portion of LT Debt", "short_term_debt_and_cpltd"),
        ("Total Current Liabilities", "total_current_liabilities"),
        ("Long-Term Debt", "long_term_debt"),
        ("Finance Lease Liabilities", "finance_lease_liabilities"),
        ("Convertible Notes (Carrying/Face)", "convertible_notes_carrying"),
        ("Unfunded Pension Liability (Pre-Tax)", "unfunded_pension_liability"),
        ("Other Non-Current Liabilities", "other_noncurrent_liabilities"),
        ("Total Liabilities", "total_liabilities"),
        ("Preferred Stock", "preferred_stock"),
        ("Common Equity", "common_equity"),
        ("Non-Controlling Interest", "non_controlling_interest"),
        ("Total Equity", "total_equity"),
    ]
    hist_bs_row_map: Dict[str, int] = {}
    for idx, (label, attr) in enumerate(bs_fields):
        r = 23 + idx
        hist_bs_row_map[attr] = r
        ws_hist.cell(row=r, column=1, value=label).font = FONT_FORMULA
        for j, brow in enumerate(spec.hist_balance):
            cell = ws_hist.cell(row=r, column=2 + j, value=getattr(brow, attr))
            cell.font = FONT_INPUT
            cell.number_format = FMT_CURR
    # FY2024 is column D (column index 4) in Historical!
    _set_col_widths(ws_hist, {1: 42, 2: 15, 3: 15, 4: 15})

    # ==========================================================================
    # SHEET 2: Assumptions (All Blue-Font Model Inputs)
    # ==========================================================================
    ws_assump["A1"] = f"{spec.company.company_name} - Modeling Assumptions & Inputs"
    ws_assump["A1"].font = FONT_TITLE

    _style_section_bar(ws_assump, 3, "Valuation & WACC Parameters", 6)
    scalar_inputs = [
        ("Risk-Free Rate", cap.risk_free_rate, FMT_PCT),                     # B4
        ("Equity Risk Premium", cap.equity_risk_premium, FMT_PCT),           # B5
        ("Size Premium", cap.size_premium, FMT_PCT),                         # B6
        ("Country Risk Premium", cap.country_risk_premium, FMT_PCT),         # B7
        ("Target Equity Weight", cap.target_equity_weight, FMT_PCT),         # B8
        ("Target Debt Weight", cap.target_debt_weight, FMT_PCT),             # B9
        ("Target Preferred Weight", cap.target_preferred_weight, FMT_PCT),   # B10
        ("Preferred Cost of Capital", cap.preferred_cost_of_capital, FMT_PCT),  # B11
        ("Marginal Tax Rate (WACC & Bridge)", cap.marginal_tax_rate, FMT_PCT),  # B12
        ("Terminal Growth Rate (g)", cap.terminal_growth_rate, FMT_PCT),     # B13
        ("Exit Multiple", cap.exit_multiple, FMT_MULT),                      # B14
        ("TV PGM Weight", feat.tv_pgm_weight, FMT_PCT),                      # B15
        ("Stub Period Fraction (Year 1)", feat.stub_fraction, FMT_NUM),      # B16
        ("SBC Add-Back Flag (1=Add Back, 0=Real Expense)", 1.0 if feat.sbc_mode == "add_back" else 0.0, FMT_NUM),  # B17
        ("Beginning NOL Balance (FY2024 End)", op.beginning_nol_balance, FMT_CURR),  # B18
        ("NOL Utilization Cap (% of EBIT)", op.nol_utilization_cap, FMT_PCT),  # B19
        ("New CapEx Useful Life (Years)", float(op.new_capex_useful_life_years or 10), FMT_INT),  # B20
        ("New CapEx First-Year Dep Factor", feat.capex_first_year_dep_factor, FMT_NUM),  # B21
        ("Basic Shares Outstanding (M)", cap.basic_shares_m, FMT_NUM),       # B22
        ("Unvested RSUs (M)", cap.rsu_shares_m, FMT_NUM),                    # B23
    ]
    for idx, (label, val, num_fmt) in enumerate(scalar_inputs):
        r = 4 + idx
        ws_assump.cell(row=r, column=1, value=label).font = FONT_FORMULA
        c = ws_assump.cell(row=r, column=2, value=val)
        c.font = FONT_INPUT
        c.number_format = num_fmt

    # Operating & NWC Forecast Drivers Table (Rows 26..40, Cols B..F = FY2025E..FY2029E)
    _style_section_bar(ws_assump, 26, "Operating, CapEx, NWC & Tax Forecast Assumptions", 6)
    ws_assump.cell(row=27, column=1, value="Assumption").font = FONT_HEADER
    for t, yr in enumerate(f_years):
        c = ws_assump.cell(row=27, column=2 + t, value=yr)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER

    ts_inputs = [
        ("SG&A % of Revenue (incl. SBC)", op.sga_pct_rev, FMT_PCT),                 # Row 28
        ("R&D % of Revenue (incl. SBC)", op.rd_pct_rev, FMT_PCT),                   # Row 29
        ("SBC Memo % of Revenue", op.sbc_pct_rev, FMT_PCT),                         # Row 30
        ("CapEx % of Revenue", op.capex_pct_rev, FMT_PCT),                          # Row 31
        ("D&A % of Revenue (if pct mode)", op.da_pct_rev or [0.0] * 5, FMT_PCT),    # Row 32
        ("Existing PP&E Depreciation Runoff ($M)", op.existing_ppe_da_schedule or [0.0] * 5, FMT_CURR),  # Row 33
        ("DSO (Days)", op.dso_days, FMT_NUM),                                       # Row 34
        ("DIO (Days)", op.dio_days, FMT_NUM),                                       # Row 35
        ("Prepaid & Other CA % of Revenue", op.prepaid_pct_rev, FMT_PCT),           # Row 36
        ("DPO (Days)", op.dpo_days, FMT_NUM),                                       # Row 37
        ("Deferred Revenue % of Revenue", op.deferred_rev_pct_rev, FMT_PCT),        # Row 38
        ("Accrued Expenses % of Total OpEx", op.accrued_pct_opex, FMT_PCT),         # Row 39
        ("Effective Cash Tax Rate", op.tax_rates, FMT_PCT),                         # Row 40
    ]
    for idx, (label, vals, num_fmt) in enumerate(ts_inputs):
        r = 28 + idx
        ws_assump.cell(row=r, column=1, value=label).font = FONT_FORMULA
        for t in range(5):
            c = ws_assump.cell(row=r, column=2 + t, value=vals[t])
            c.font = FONT_INPUT
            c.number_format = num_fmt

    # FX Curve Table (Row 42..44) if applicable
    fx_row = 44
    if op.fx_curve is not None:
        _style_section_bar(ws_assump, 42, f"FX Forecast Curve (USD per 1 {op.fx_curve.foreign_currency})", 6)
        ws_assump.cell(row=43, column=1, value="FY2024 Spot / Forecast").font = FONT_HEADER
        ws_assump.cell(row=44, column=1, value=f"USD / {op.fx_curve.foreign_currency}").font = FONT_FORMULA
        for t in range(5):
            ws_assump.cell(row=43, column=2 + t, value=f_years[t]).font = FONT_HEADER
            c = ws_assump.cell(row=44, column=2 + t, value=op.fx_curve.forecast_usd_per_fx[t])
            c.font = FONT_INPUT
            c.number_format = "0.000"

    _set_col_widths(ws_assump, {1: 42, 2: 14, 3: 14, 4: 14, 5: 14, 6: 14})

    # ==========================================================================
    # SHEET 4: Revenue_Build (Dynamic Segment / FX / Driver Model)
    # ==========================================================================
    ws_rev["A1"] = f"{spec.company.company_name} - Revenue & Gross Profit Build"
    ws_rev["A1"].font = FONT_TITLE
    # Columns: B = FY2024 Base, C..G = FY2025E..FY2029E
    ws_rev.cell(row=3, column=1, value="Line Item").font = FONT_HEADER
    for idx_c, lbl in enumerate(["FY2024"] + f_years):
        c = ws_rev.cell(row=3, column=2 + idx_c, value=lbl)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER

    curr_r = 4
    rev_total_rows: List[int] = []
    gp_total_rows: List[int] = []

    if feat.revenue_mode == "multi_segment":
        assert op.segments is not None
        for seg in op.segments:
            _style_section_bar(ws_rev, curr_r, f"Segment: {seg.name} ({seg.currency})", 7)
            curr_r += 1
            r_growth = curr_r
            ws_rev.cell(row=r_growth, column=1, value="Local Growth Rate").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_growth, column=3 + t, value=seg.forecast_growth_local[t])
                c.font = FONT_INPUT
                c.number_format = FMT_PCT
            curr_r += 1

            r_local = curr_r
            ws_rev.cell(row=r_local, column=1, value=f"Revenue ({seg.currency} M)").font = FONT_FORMULA
            c0 = ws_rev.cell(row=r_local, column=2, value=seg.hist_revenue_local[-1])
            c0.font = FONT_INPUT
            c0.number_format = FMT_CURR
            for t in range(5):
                col_prev = get_column_letter(2 + t)
                col_curr = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_local, column=3 + t, value=f"={col_prev}{r_local}*(1+{col_curr}{r_growth})")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 1

            if seg.currency != "USD":
                r_usd = curr_r
                ws_rev.cell(row=r_usd, column=1, value="Revenue (USD M)").font = FONT_FORMULA
                for t in range(5):
                    col_curr = get_column_letter(3 + t)
                    fx_col = get_column_letter(2 + t)  # Assumptions B..F
                    c = ws_rev.cell(row=r_usd, column=3 + t, value=f"={col_curr}{r_local}*Assumptions!{fx_col}{fx_row}")
                    c.font = FONT_FORMULA
                    c.number_format = FMT_CURR
                rev_row_use = r_usd
                curr_r += 1
            else:
                rev_row_use = r_local

            r_gm = curr_r
            ws_rev.cell(row=r_gm, column=1, value="Gross Margin (excl. D&A)").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_gm, column=3 + t, value=seg.forecast_gm[t])
                c.font = FONT_INPUT
                c.number_format = FMT_PCT
            curr_r += 1

            r_gp = curr_r
            ws_rev.cell(row=r_gp, column=1, value="Segment Gross Profit (USD M)").font = FONT_FORMULA
            for t in range(5):
                col_curr = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_gp, column=3 + t, value=f"={col_curr}{rev_row_use}*{col_curr}{r_gm}")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 2

            rev_total_rows.append(rev_row_use)
            gp_total_rows.append(r_gp)
    else:
        assert op.drivers is not None
        drv = op.drivers
        _style_section_bar(ws_rev, curr_r, f"Core Revenue Build ({drv.mode})", 7)
        curr_r += 1

        if drv.mode == "saas_drivers":
            base_core = spec.hist_income[-1].revenue
            if drv.fx_secondary_segment is not None and op.fx_curve is not None:
                base_core -= drv.fx_secondary_segment.hist_revenue_local[-1] * op.fx_curve.hist_usd_per_fx[-1]
            r_nrr = curr_r
            ws_rev.cell(row=r_nrr, column=1, value="Net Revenue Retention (NRR)").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_nrr, column=3 + t, value=drv.annual_nrr[t])  # type: ignore[index]
                c.font = FONT_INPUT
                c.number_format = FMT_PCT
            curr_r += 1

            r_newc = curr_r
            ws_rev.cell(row=r_newc, column=1, value="New Customers Added (thousands)").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_newc, column=3 + t, value=drv.annual_new_customers_k[t])  # type: ignore[index]
                c.font = FONT_INPUT
                c.number_format = FMT_NUM
            curr_r += 1

            r_arpu = curr_r
            ws_rev.cell(row=r_arpu, column=1, value="New Customer ARPU (USD/yr)").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_arpu, column=3 + t, value=drv.new_customer_arpu_usd[t])  # type: ignore[index]
                c.font = FONT_INPUT
                c.number_format = FMT_CURR
            curr_r += 1

            r_core = curr_r
            ws_rev.cell(row=r_core, column=1, value="Core SaaS Revenue (USD M)").font = FONT_FORMULA
            c0 = ws_rev.cell(row=r_core, column=2, value=base_core)
            c0.font = FONT_INPUT
            c0.number_format = FMT_CURR
            for t in range(5):
                prev_col = get_column_letter(2 + t)
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(
                    row=r_core,
                    column=3 + t,
                    value=f"={prev_col}{r_core}*{curr_col}{r_nrr}+({curr_col}{r_newc}*{curr_col}{r_arpu})/1000",
                )
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 1

        elif drv.mode == "volume_price":
            r_vg = curr_r
            ws_rev.cell(row=r_vg, column=1, value="Volume Growth Rate").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_vg, column=3 + t, value=drv.volume_growth[t])  # type: ignore[index]
                c.font = FONT_INPUT
                c.number_format = FMT_PCT
            curr_r += 1

            r_vol = curr_r
            ws_rev.cell(row=r_vol, column=1, value="Unit Volume (M)").font = FONT_FORMULA
            ws_rev.cell(row=r_vol, column=2, value=drv.base_volume_m).font = FONT_INPUT
            for t in range(5):
                prev_col = get_column_letter(2 + t)
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_vol, column=3 + t, value=f"={prev_col}{r_vol}*(1+{curr_col}{r_vg})")
                c.font = FONT_FORMULA
                c.number_format = FMT_NUM
            curr_r += 1

            r_ag = curr_r
            ws_rev.cell(row=r_ag, column=1, value="ASP Growth Rate").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_ag, column=3 + t, value=drv.asp_growth[t])  # type: ignore[index]
                c.font = FONT_INPUT
                c.number_format = FMT_PCT
            curr_r += 1

            r_asp = curr_r
            ws_rev.cell(row=r_asp, column=1, value="Average Selling Price (USD)").font = FONT_FORMULA
            ws_rev.cell(row=r_asp, column=2, value=drv.base_asp_usd).font = FONT_INPUT
            for t in range(5):
                prev_col = get_column_letter(2 + t)
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_asp, column=3 + t, value=f"={prev_col}{r_asp}*(1+{curr_col}{r_ag})")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 1

            r_core = curr_r
            ws_rev.cell(row=r_core, column=1, value="Core Product Revenue (USD M)").font = FONT_FORMULA
            for t in range(5):
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_core, column=3 + t, value=f"={curr_col}{r_vol}*{curr_col}{r_asp}")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 1

        else:  # store_sssg
            r_net = curr_r
            ws_rev.cell(row=r_net, column=1, value="Net New Stores Opened").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_net, column=3 + t, value=drv.net_new_stores[t])  # type: ignore[index]
                c.font = FONT_INPUT
                c.number_format = FMT_INT
            curr_r += 1

            r_end = curr_r
            ws_rev.cell(row=r_end, column=1, value="Ending Store Count").font = FONT_FORMULA
            ws_rev.cell(row=r_end, column=2, value=drv.base_ending_stores).font = FONT_INPUT
            for t in range(5):
                prev_col = get_column_letter(2 + t)
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_end, column=3 + t, value=f"={prev_col}{r_end}+{curr_col}{r_net}")
                c.font = FONT_FORMULA
                c.number_format = FMT_INT
            curr_r += 1

            r_avg = curr_r
            ws_rev.cell(row=r_avg, column=1, value="Average Store Count").font = FONT_FORMULA
            for t in range(5):
                prev_col = get_column_letter(2 + t)
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_avg, column=3 + t, value=f"=({prev_col}{r_end}+{curr_col}{r_end})/2")
                c.font = FONT_FORMULA
                c.number_format = FMT_NUM
            curr_r += 1

            r_sssg = curr_r
            ws_rev.cell(row=r_sssg, column=1, value="Same-Store Sales Growth (SSSG)").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_sssg, column=3 + t, value=drv.sssg_rates[t])  # type: ignore[index]
                c.font = FONT_INPUT
                c.number_format = FMT_PCT
            curr_r += 1

            r_rps = curr_r
            ws_rev.cell(row=r_rps, column=1, value="Revenue per Store (USD M)").font = FONT_FORMULA
            ws_rev.cell(row=r_rps, column=2, value=drv.base_rev_per_store_m).font = FONT_INPUT
            for t in range(5):
                prev_col = get_column_letter(2 + t)
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_rps, column=3 + t, value=f"={prev_col}{r_rps}*(1+{curr_col}{r_sssg})")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 1

            r_core = curr_r
            ws_rev.cell(row=r_core, column=1, value="Core Retail Revenue (USD M)").font = FONT_FORMULA
            for t in range(5):
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_core, column=3 + t, value=f"={curr_col}{r_avg}*{curr_col}{r_rps}")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 1

        r_gm = curr_r
        ws_rev.cell(row=r_gm, column=1, value="Core Gross Margin (excl. D&A)").font = FONT_FORMULA
        for t in range(5):
            c = ws_rev.cell(row=r_gm, column=3 + t, value=drv.forecast_gm[t])
            c.font = FONT_INPUT
            c.number_format = FMT_PCT
        curr_r += 1

        r_gp = curr_r
        ws_rev.cell(row=r_gp, column=1, value="Core Gross Profit (USD M)").font = FONT_FORMULA
        for t in range(5):
            curr_col = get_column_letter(3 + t)
            c = ws_rev.cell(row=r_gp, column=3 + t, value=f"={curr_col}{r_core}*{curr_col}{r_gm}")
            c.font = FONT_FORMULA
            c.number_format = FMT_CURR
        curr_r += 2
        rev_total_rows.append(r_core)
        gp_total_rows.append(r_gp)

        if drv.fx_secondary_segment is not None:
            seg = drv.fx_secondary_segment
            _style_section_bar(ws_rev, curr_r, f"Secondary FX Segment: {seg.name} ({seg.currency})", 7)
            curr_r += 1
            r_sg = curr_r
            ws_rev.cell(row=r_sg, column=1, value="Local Growth Rate").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_sg, column=3 + t, value=seg.forecast_growth_local[t])
                c.font = FONT_INPUT
                c.number_format = FMT_PCT
            curr_r += 1

            r_sl = curr_r
            ws_rev.cell(row=r_sl, column=1, value=f"Revenue ({seg.currency} M)").font = FONT_FORMULA
            ws_rev.cell(row=r_sl, column=2, value=seg.hist_revenue_local[-1]).font = FONT_INPUT
            for t in range(5):
                prev_col = get_column_letter(2 + t)
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_sl, column=3 + t, value=f"={prev_col}{r_sl}*(1+{curr_col}{r_sg})")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 1

            r_su = curr_r
            ws_rev.cell(row=r_su, column=1, value="Revenue (USD M)").font = FONT_FORMULA
            for t in range(5):
                curr_col = get_column_letter(3 + t)
                fx_col = get_column_letter(2 + t)
                c = ws_rev.cell(row=r_su, column=3 + t, value=f"={curr_col}{r_sl}*Assumptions!{fx_col}{fx_row}")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 1

            r_sgm = curr_r
            ws_rev.cell(row=r_sgm, column=1, value="Gross Margin (excl. D&A)").font = FONT_FORMULA
            for t in range(5):
                c = ws_rev.cell(row=r_sgm, column=3 + t, value=seg.forecast_gm[t])
                c.font = FONT_INPUT
                c.number_format = FMT_PCT
            curr_r += 1

            r_sgp = curr_r
            ws_rev.cell(row=r_sgp, column=1, value="Gross Profit (USD M)").font = FONT_FORMULA
            for t in range(5):
                curr_col = get_column_letter(3 + t)
                c = ws_rev.cell(row=r_sgp, column=3 + t, value=f"={curr_col}{r_su}*{curr_col}{r_sgm}")
                c.font = FONT_FORMULA
                c.number_format = FMT_CURR
            curr_r += 2
            rev_total_rows.append(r_su)
            gp_total_rows.append(r_sgp)

    # Consolidated Revenue & Gross Profit Totals on Revenue_Build
    _style_section_bar(ws_rev, curr_r, "Consolidated Revenue & Gross Profit Summary", 7)
    curr_r += 1
    row_cons_rev = curr_r
    ws_rev.cell(row=row_cons_rev, column=1, value="Consolidated Revenue (USD M)").font = FONT_BOLD
    for t in range(5):
        col = get_column_letter(3 + t)
        expr = "+".join(f"{col}{r}" for r in rev_total_rows)
        c = ws_rev.cell(row=row_cons_rev, column=3 + t, value=f"={expr}")
        c.font = FONT_BOLD
        c.number_format = FMT_CURR
        c.border = TOTAL_BORDER
    curr_r += 1

    row_cons_gp = curr_r
    ws_rev.cell(row=row_cons_gp, column=1, value="Consolidated Gross Profit (USD M)").font = FONT_BOLD
    for t in range(5):
        col = get_column_letter(3 + t)
        expr = "+".join(f"{col}{r}" for r in gp_total_rows)
        c = ws_rev.cell(row=row_cons_gp, column=3 + t, value=f"={expr}")
        c.font = FONT_BOLD
        c.number_format = FMT_CURR
        c.border = TOTAL_BORDER
    _set_col_widths(ws_rev, {1: 38, 2: 14, 3: 14, 4: 14, 5: 14, 6: 14, 7: 14})

    # ==========================================================================
    # SHEET 5: Operating_and_NWC (IS Forecast, PP&E Waterfall, NOL, Granular NWC)
    # ==========================================================================
    ws_op["A1"] = f"{spec.company.company_name} - Operating Model, PP&E, Taxes/NOL & NWC"
    ws_op["A1"].font = FONT_TITLE
    # Columns: B = FY2024, C..G = FY2025E..FY2029E
    ws_op.cell(row=3, column=1, value="Line Item (USD millions)").font = FONT_HEADER
    for idx_c, lbl in enumerate(["FY2024"] + f_years):
        c = ws_op.cell(row=3, column=2 + idx_c, value=lbl)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER

    # Operating rows:
    # 4: Revenue, 5: Gross Profit, 6: COGS, 7: SG&A, 8: R&D, 9: Total OpEx, 10: SBC Memo,
    # 11: EBITDA, 12: CapEx, 13: Existing PP&E D&A, 14: New CapEx Cohort D&A, 15: Total D&A, 16: EBIT
    op_labels = {
        4: "Consolidated Revenue",
        5: "Gross Profit (excl. D&A)",
        6: "COGS (excl. D&A)",
        7: "SG&A (incl. SBC)",
        8: "R&D (incl. SBC)",
        9: "Total Operating Expenses",
        10: "Stock-Based Compensation (Memo)",
        11: "EBITDA",
        12: "Capital Expenditures (CapEx)",
        13: "Existing PP&E Depreciation",
        14: "New CapEx Cohort Depreciation",
        15: "Total D&A",
        16: "EBIT",
    }
    for r, lbl in op_labels.items():
        ws_op.cell(row=r, column=1, value=lbl).font = FONT_BOLD if r in (4, 11, 15, 16) else FONT_FORMULA

    for t in range(5):
        col = get_column_letter(3 + t)
        a_col = get_column_letter(2 + t)  # Assumptions B..F
        ws_op.cell(row=4, column=3 + t, value=f"=Revenue_Build!{col}{row_cons_rev}").number_format = FMT_CURR
        ws_op.cell(row=5, column=3 + t, value=f"=Revenue_Build!{col}{row_cons_gp}").number_format = FMT_CURR
        ws_op.cell(row=6, column=3 + t, value=f"={col}4-{col}5").number_format = FMT_CURR
        ws_op.cell(row=7, column=3 + t, value=f"={col}4*Assumptions!{a_col}28").number_format = FMT_CURR
        ws_op.cell(row=8, column=3 + t, value=f"={col}4*Assumptions!{a_col}29").number_format = FMT_CURR
        ws_op.cell(row=9, column=3 + t, value=f"={col}7+{col}8").number_format = FMT_CURR
        ws_op.cell(row=10, column=3 + t, value=f"={col}4*Assumptions!{a_col}30").number_format = FMT_CURR
        ws_op.cell(row=11, column=3 + t, value=f"={col}5-{col}9").number_format = FMT_CURR
        ws_op.cell(row=12, column=3 + t, value=f"={col}4*Assumptions!{a_col}31").number_format = FMT_CURR

        if feat.da_mode == "ppe_waterfall":
            ws_op.cell(row=13, column=3 + t, value=f"=Assumptions!{a_col}33").number_format = FMT_CURR
            # New CapEx cohort depreciation: sum_{j=0..t} CapEx_j / life * (first_yr_fac if j==t else 1)
            # (All useful lives >= 7 > 5 so no cohort expires within the 5-year forecast window!)
            terms = []
            for j in range(t + 1):
                j_col = get_column_letter(3 + j)
                if j == t:
                    terms.append(f"({j_col}12/Assumptions!$B$20*Assumptions!$B$21)")
                else:
                    terms.append(f"({j_col}12/Assumptions!$B$20)")
            ws_op.cell(row=14, column=3 + t, value="=" + "+".join(terms)).number_format = FMT_CURR
            ws_op.cell(row=15, column=3 + t, value=f"={col}13+{col}14").number_format = FMT_CURR
        else:
            ws_op.cell(row=13, column=3 + t, value=0.0).number_format = FMT_CURR
            ws_op.cell(row=14, column=3 + t, value=0.0).number_format = FMT_CURR
            ws_op.cell(row=15, column=3 + t, value=f"={col}4*Assumptions!{a_col}32").number_format = FMT_CURR

        ws_op.cell(row=16, column=3 + t, value=f"={col}11-{col}15").number_format = FMT_CURR

    # Section: Taxes & NOL Schedule (Rows 18..24)
    _style_section_bar(ws_op, 18, "Cash Taxes, NOL Roll-Forward & NOPAT", 7)
    tax_labels = {
        19: "Beginning NOL Balance",
        20: "NOL Utilized (80% Taxable EBIT Cap)",
        21: "Ending NOL Balance",
        22: "Taxable EBIT",
        23: "Cash Income Taxes",
        24: "NOPAT",
    }
    for r, lbl in tax_labels.items():
        ws_op.cell(row=r, column=1, value=lbl).font = FONT_BOLD if r == 24 else FONT_FORMULA

    # FY2024 Ending NOL Balance in B21
    ws_op.cell(row=21, column=2, value="=Assumptions!B18").number_format = FMT_CURR
    for t in range(5):
        prev_col = get_column_letter(2 + t)
        col = get_column_letter(3 + t)
        a_col = get_column_letter(2 + t)
        if feat.tax_mode == "nol_80_cap":
            ws_op.cell(row=19, column=3 + t, value=f"={prev_col}21").number_format = FMT_CURR
            ws_op.cell(
                row=20,
                column=3 + t,
                value=f"=IF({col}16>0,MIN({col}19,Assumptions!$B$19*{col}16),0)",
            ).number_format = FMT_CURR
            ws_op.cell(
                row=21,
                column=3 + t,
                value=f"={col}19-{col}20+MAX(0,-{col}16)",
            ).number_format = FMT_CURR
            ws_op.cell(row=22, column=3 + t, value=f"=MAX(0,{col}16-{col}20)").number_format = FMT_CURR
            ws_op.cell(row=23, column=3 + t, value=f"={col}22*Assumptions!{a_col}40").number_format = FMT_CURR
        else:
            ws_op.cell(row=19, column=3 + t, value="=0").number_format = FMT_CURR
            ws_op.cell(row=20, column=3 + t, value="=0").number_format = FMT_CURR
            ws_op.cell(row=21, column=3 + t, value="=0").number_format = FMT_CURR
            ws_op.cell(row=22, column=3 + t, value=f"=MAX(0,{col}16)").number_format = FMT_CURR
            ws_op.cell(row=23, column=3 + t, value=f"={col}22*Assumptions!{a_col}40").number_format = FMT_CURR
        ws_op.cell(row=24, column=3 + t, value=f"={col}16-{col}23").number_format = FMT_CURR

    # Section: Granular Operating NWC Schedule (Rows 26..36)
    _style_section_bar(ws_op, 26, "Operating Net Working Capital (Excl. Cash, Marketable Sec., Restricted Cash & ST Debt)", 7)
    nwc_labels = {
        27: "Accounts Receivable",
        28: "Inventory",
        29: "Prepaid & Other Operating CA",
        30: "Total Operating Current Assets",
        31: "Accounts Payable",
        32: "Deferred Revenue",
        33: "Accrued Expenses",
        34: "Total Operating Current Liabilities",
        35: "Operating Net Working Capital (NWC)",
        36: "Change in Operating NWC (Delta NWC)",
    }
    for r, lbl in nwc_labels.items():
        ws_op.cell(row=r, column=1, value=lbl).font = FONT_BOLD if r in (30, 34, 35, 36) else FONT_FORMULA

    # FY2024 Base Operating NWC linked directly from Historical BS (Col D)
    ws_op.cell(row=27, column=2, value=f"=Historical!D{hist_bs_row_map['accounts_receivable']}").number_format = FMT_CURR
    ws_op.cell(row=28, column=2, value=f"=Historical!D{hist_bs_row_map['inventory']}").number_format = FMT_CURR
    ws_op.cell(row=29, column=2, value=f"=Historical!D{hist_bs_row_map['prepaid_and_other_ca']}").number_format = FMT_CURR
    ws_op.cell(row=30, column=2, value="=SUM(B27:B29)").number_format = FMT_CURR
    ws_op.cell(row=31, column=2, value=f"=Historical!D{hist_bs_row_map['accounts_payable']}").number_format = FMT_CURR
    ws_op.cell(row=32, column=2, value=f"=Historical!D{hist_bs_row_map['deferred_revenue']}").number_format = FMT_CURR
    ws_op.cell(row=33, column=2, value=f"=Historical!D{hist_bs_row_map['accrued_expenses']}").number_format = FMT_CURR
    ws_op.cell(row=34, column=2, value="=SUM(B31:B33)").number_format = FMT_CURR
    ws_op.cell(row=35, column=2, value="=B30-B34").number_format = FMT_CURR

    for t in range(5):
        prev_col = get_column_letter(2 + t)
        col = get_column_letter(3 + t)
        a_col = get_column_letter(2 + t)
        ws_op.cell(row=27, column=3 + t, value=f"={col}4*Assumptions!{a_col}34/365").number_format = FMT_CURR
        ws_op.cell(row=28, column=3 + t, value=f"={col}6*Assumptions!{a_col}35/365").number_format = FMT_CURR
        ws_op.cell(row=29, column=3 + t, value=f"={col}4*Assumptions!{a_col}36").number_format = FMT_CURR
        ws_op.cell(row=30, column=3 + t, value=f"=SUM({col}27:{col}29)").number_format = FMT_CURR
        ws_op.cell(row=31, column=3 + t, value=f"={col}6*Assumptions!{a_col}37/365").number_format = FMT_CURR
        ws_op.cell(row=32, column=3 + t, value=f"={col}4*Assumptions!{a_col}38").number_format = FMT_CURR
        ws_op.cell(row=33, column=3 + t, value=f"={col}9*Assumptions!{a_col}39").number_format = FMT_CURR
        ws_op.cell(row=34, column=3 + t, value=f"=SUM({col}31:{col}33)").number_format = FMT_CURR
        ws_op.cell(row=35, column=3 + t, value=f"={col}30-{col}34").number_format = FMT_CURR
        ws_op.cell(row=36, column=3 + t, value=f"={col}35-{prev_col}35").number_format = FMT_CURR

    _set_col_widths(ws_op, {1: 42, 2: 14, 3: 14, 4: 14, 5: 14, 6: 14, 7: 14})

    # ==========================================================================
    # SHEET 6: WACC_and_DCF (Peer Hamada Table, Debt Tranches, WACC, UFCF & EV)
    # ==========================================================================
    ws_wacc["A1"] = f"{spec.company.company_name} - Bottom-Up WACC & DCF Valuation"
    ws_wacc["A1"].font = FONT_TITLE

    # Peer Comps Table (Rows 3..9)
    _style_section_bar(ws_wacc, 3, "Comparable Companies - Hamada Unlevering", 7)
    peer_headers = ["Peer", "Equity Beta", "Market Cap", "Total Debt", "Tax Rate", "D/E Ratio", "Unlevered Beta"]
    for idx_h, h in enumerate(peer_headers):
        c = ws_wacc.cell(row=4, column=1 + idx_h, value=h)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER
    peer_start = 5
    for idx_p, p in enumerate(cap.peers):
        r = peer_start + idx_p
        ws_wacc.cell(row=r, column=1, value=f"{p.peer_name} ({p.ticker})").font = FONT_FORMULA
        ws_wacc.cell(row=r, column=2, value=p.equity_beta).font = FONT_INPUT
        ws_wacc.cell(row=r, column=3, value=p.market_cap).font = FONT_INPUT
        ws_wacc.cell(row=r, column=4, value=p.total_debt).font = FONT_INPUT
        ws_wacc.cell(row=r, column=5, value=p.tax_rate).font = FONT_INPUT
        ws_wacc.cell(row=r, column=6, value=f"=D{r}/C{r}").number_format = FMT_PCT
        ws_wacc.cell(row=r, column=7, value=f"=B{r}/(1+(1-E{r})*F{r})").number_format = FMT_NUM
    peer_end = peer_start + len(cap.peers) - 1

    # Debt Tranches Table (Rows 12..18)
    _style_section_bar(ws_wacc, 12, "Debt Schedule - Weighted Average Pre-Tax Cost of Debt", 7)
    debt_headers = ["Debt Tranche", "Principal ($M)", "Coupon", "Market YTM", "Maturity", "Convertible?", "Conv. Price"]
    for idx_h, h in enumerate(debt_headers):
        c = ws_wacc.cell(row=13, column=1 + idx_h, value=h)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER
    debt_start = 14
    for idx_d, d in enumerate(cap.debt_tranches):
        r = debt_start + idx_d
        ws_wacc.cell(row=r, column=1, value=d.tranche_name).font = FONT_FORMULA
        ws_wacc.cell(row=r, column=2, value=d.principal).font = FONT_INPUT
        ws_wacc.cell(row=r, column=3, value=d.coupon_rate).font = FONT_INPUT
        ws_wacc.cell(row=r, column=4, value=d.market_ytm).font = FONT_INPUT
        ws_wacc.cell(row=r, column=5, value=d.maturity_year).font = FONT_INPUT
        ws_wacc.cell(row=r, column=6, value="Yes" if d.is_convertible else "No").font = FONT_INPUT
        ws_wacc.cell(row=r, column=7, value=d.conversion_price if d.conversion_price else 0.0).font = FONT_INPUT
    debt_end = debt_start + len(cap.debt_tranches) - 1

    # WACC Summary Block (Rows 21..27, Values in Col B)
    _style_section_bar(ws_wacc, 21, "WACC Build", 7)
    agg_fn = "MEDIAN" if feat.peer_beta_agg == "median" else "AVERAGE"
    wacc_rows = [
        (22, f"Peer Unlevered Beta ({feat.peer_beta_agg})", f"={agg_fn}(G{peer_start}:G{peer_end})", FMT_NUM),
        (23, "Re-levered Target Beta (Hamada)", "=B22*(1+(1-Assumptions!B12)*(Assumptions!B9/Assumptions!B8))", FMT_NUM),
        (24, "Cost of Equity (Ke)", "=Assumptions!B4+B23*Assumptions!B5+Assumptions!B6+Assumptions!B7", FMT_PCT),
        (25, "Pre-Tax Cost of Debt (Kd)", f"=SUMPRODUCT(B{debt_start}:B{debt_end},D{debt_start}:D{debt_end})/SUM(B{debt_start}:B{debt_end})", FMT_PCT),
        (26, "After-Tax Cost of Debt", "=B25*(1-Assumptions!B12)", FMT_PCT),
        (27, "WACC", "=Assumptions!B8*B24+Assumptions!B9*B26+Assumptions!B10*Assumptions!B11", FMT_PCT),
    ]
    for r, lbl, fml, fmt in wacc_rows:
        ws_wacc.cell(row=r, column=1, value=lbl).font = FONT_BOLD if r == 27 else FONT_FORMULA
        c = ws_wacc.cell(row=r, column=2, value=fml)
        c.font = FONT_BOLD if r == 27 else FONT_FORMULA
        c.number_format = fmt

    # UFCF & Present Value Table (Rows 29..36, Cols C..G = FY2025E..FY2029E)
    _style_section_bar(ws_wacc, 29, "Unlevered Free Cash Flow & Discounting", 7)
    ws_wacc.cell(row=30, column=1, value="Line Item").font = FONT_HEADER
    for t, yr in enumerate(f_years):
        c = ws_wacc.cell(row=30, column=3 + t, value=yr)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER

    ws_wacc.cell(row=31, column=1, value="Full-Year UFCF ($M)").font = FONT_BOLD
    ws_wacc.cell(row=32, column=1, value="Stub-Adjusted UFCF ($M)").font = FONT_FORMULA
    ws_wacc.cell(row=33, column=1, value="Discount Period (Years)").font = FONT_FORMULA
    ws_wacc.cell(row=34, column=1, value="Discount Factor").font = FONT_FORMULA
    ws_wacc.cell(row=35, column=1, value="Present Value of UFCF ($M)").font = FONT_BOLD

    for t in range(5):
        col = get_column_letter(3 + t)
        ws_wacc.cell(
            row=31,
            column=3 + t,
            value=f"=Operating_and_NWC!{col}24+Operating_and_NWC!{col}15+Assumptions!$B$17*Operating_and_NWC!{col}10-Operating_and_NWC!{col}12-Operating_and_NWC!{col}36",
        ).number_format = FMT_CURR
        if t == 0:
            ws_wacc.cell(row=32, column=3 + t, value=f"={col}31*Assumptions!$B$16").number_format = FMT_CURR
            if feat.discounting_convention == "mid_year":
                ws_wacc.cell(row=33, column=3 + t, value="=Assumptions!$B$16/2").number_format = FMT_NUM
            else:
                ws_wacc.cell(row=33, column=3 + t, value="=Assumptions!$B$16").number_format = FMT_NUM
        else:
            ws_wacc.cell(row=32, column=3 + t, value=f"={col}31").number_format = FMT_CURR
            if feat.discounting_convention == "mid_year":
                ws_wacc.cell(row=33, column=3 + t, value=f"=Assumptions!$B$16+{t}-0.5").number_format = FMT_NUM
            else:
                ws_wacc.cell(row=33, column=3 + t, value=f"=Assumptions!$B$16+{t}").number_format = FMT_NUM
        ws_wacc.cell(row=34, column=3 + t, value=f"=1/((1+$B$27)^{col}33)").number_format = "0.0000"
        ws_wacc.cell(row=35, column=3 + t, value=f"={col}32*{col}34").number_format = FMT_CURR

    # Enterprise Value Summary (Rows 38..45, Col B)
    _style_section_bar(ws_wacc, 38, "Terminal Value & Enterprise Value", 7)
    tv_metric_ref = "Operating_and_NWC!G16" if feat.tv_mode == "blended_ebit" else "Operating_and_NWC!G11"
    ev_rows = [
        (39, "Sum of PV of Forecast UFCF", "=SUM(C35:G35)", FMT_CURR),
        (40, "Terminal Value - Perpetuity Growth (PGM)", "=G31*(1+Assumptions!B13)/(B27-Assumptions!B13)", FMT_CURR),
        (41, "Terminal Value - Exit Multiple", f"={tv_metric_ref}*Assumptions!B14", FMT_CURR),
        (42, "Blended Terminal Value", "=Assumptions!B15*B40+(1-Assumptions!B15)*B41", FMT_CURR),
        (43, "Terminal Value Discount Period (End of Y5)", "=Assumptions!B16+4", FMT_NUM),
        (44, "Present Value of Terminal Value", "=B42/((1+B27)^B43)", FMT_CURR),
        (45, "Implied Enterprise Value", "=B39+B44", FMT_CURR),
    ]
    for r, lbl, fml, fmt in ev_rows:
        ws_wacc.cell(row=r, column=1, value=lbl).font = FONT_BOLD if r == 45 else FONT_FORMULA
        c = ws_wacc.cell(row=r, column=2, value=fml)
        c.font = FONT_BOLD if r == 45 else FONT_FORMULA
        c.number_format = fmt
    _set_col_widths(ws_wacc, {1: 42, 2: 16, 3: 14, 4: 14, 5: 14, 6: 14, 7: 16})

    # ==========================================================================
    # SHEET 7: Bridge_and_Dilution (EV Bridge + Exact Circular-Free TSM/Conv MIN)
    # ==========================================================================
    ws_bridge["A1"] = f"{spec.company.company_name} - Equity Bridge, Convertibles & TSM Dilution"
    ws_bridge["A1"].font = FONT_TITLE

    _style_section_bar(ws_bridge, 3, "Option Tranches (Sorted by Strike Price Ascending)", 4)
    for idx_h, h in enumerate(["Option Tranche", "Shares (M)", "Strike Price ($)", "Cumulative Proceeds ($M)"]):
        c = ws_bridge.cell(row=4, column=1 + idx_h, value=h)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER

    sorted_opts = sorted(cap.option_tranches, key=lambda o: o.strike_price)
    opt_start = 5
    for idx_o, opt in enumerate(sorted_opts):
        r = opt_start + idx_o
        ws_bridge.cell(row=r, column=1, value=opt.tranche_name).font = FONT_FORMULA
        ws_bridge.cell(row=r, column=2, value=opt.shares_m).font = FONT_INPUT
        ws_bridge.cell(row=r, column=3, value=opt.strike_price).font = FONT_INPUT
        ws_bridge.cell(row=r, column=4, value=f"=B{r}*C{r}").number_format = FMT_CURR
    opt_end = opt_start + len(sorted_opts) - 1

    # Convertible Note parameters (Rows 10..12)
    conv_tranches = [d for d in cap.debt_tranches if d.is_convertible]
    conv_face = sum(d.principal for d in conv_tranches)
    conv_price = conv_tranches[0].conversion_price if conv_tranches else 0.0
    _style_section_bar(ws_bridge, 9, "Convertible Debt Parameters", 4)
    ws_bridge.cell(row=10, column=1, value="Convertible Notes Face Value ($M)").font = FONT_FORMULA
    ws_bridge.cell(row=10, column=2, value=f"=Historical!D{hist_bs_row_map['convertible_notes_carrying']}").number_format = FMT_CURR
    ws_bridge.cell(row=11, column=1, value="Conversion Price ($/share)").font = FONT_FORMULA
    ws_bridge.cell(row=11, column=2, value=conv_price or 0.0).font = FONT_INPUT
    ws_bridge.cell(row=12, column=1, value="Conversion Shares if Converted (M)").font = FONT_FORMULA
    ws_bridge.cell(row=12, column=2, value="=IF(B11>0,B10/B11,0)").number_format = FMT_NUM

    # Bridge Inputs & Exact TSM Equilibrium (Rows 14..32)
    _style_section_bar(ws_bridge, 14, "Enterprise-to-Equity Value Bridge", 4)
    bridge_base_rows = [
        (15, "Enterprise Value", "=WACC_and_DCF!B45"),
        (16, "(+) Unrestricted Cash & Marketable Securities", f"=Historical!D{hist_bs_row_map['cash_and_equivalents']}+Historical!D{hist_bs_row_map['marketable_securities']}"),
        (17, "(+) Equity Method Investments", f"=Historical!D{hist_bs_row_map['equity_method_investments']}"),
        (18, "(-) Non-Convertible Total Debt (incl. Finance Leases)", f"=Historical!D{hist_bs_row_map['short_term_debt_and_cpltd']}+Historical!D{hist_bs_row_map['long_term_debt']}+Historical!D{hist_bs_row_map['finance_lease_liabilities']}"),
        (19, "(-) Preferred Stock", f"=Historical!D{hist_bs_row_map['preferred_stock']}"),
        (20, "(-) Non-Controlling Interest", f"=Historical!D{hist_bs_row_map['non_controlling_interest']}"),
        (21, "(-) After-Tax Unfunded Pension Liability", f"=Historical!D{hist_bs_row_map['unfunded_pension_liability']}*(1-Assumptions!B12)"),
        (22, "Equity Value (If Convertible Remains Debt)", "=B15+B16+B17-(B18+B10)-B19-B20-B21"),
        (23, "Equity Value (If Convertible Converts)", "=B15+B16+B17-B18-B19-B20-B21"),
        (24, "Base Diluted Shares Ex-Options (No Conv)", "=Assumptions!B22+Assumptions!B23"),
        (25, "Base Diluted Shares Ex-Options (With Conv)", "=B24+B12"),
    ]
    for r, lbl, fml in bridge_base_rows:
        ws_bridge.cell(row=r, column=1, value=lbl).font = FONT_FORMULA
        c = ws_bridge.cell(row=r, column=2, value=fml)
        c.font = FONT_FORMULA
        c.number_format = FMT_NUM if r in (24, 25) else FMT_CURR

    # Circular-free exact TSM equilibrium helper formula builder!
    # P_TSM(E, S) = MIN_{k=0..m} (E + sum_{i<=k} n_i*K_i) / (S + sum_{i<=k} n_i)
    def _tsm_min_expr(eq_ref: str, sh_ref: str, sheet_prefix: str = "") -> str:
        p = sheet_prefix
        cands = [f"({eq_ref})/({sh_ref})"]
        for k in range(1, len(sorted_opts) + 1):
            r_k = opt_start + k - 1
            proc_sum = f"SUM({p}$D${opt_start}:{p}$D${r_k})"
            sh_sum = f"SUM({p}$B${opt_start}:{p}$B${r_k})"
            cands.append(f"(({eq_ref})+{proc_sum})/(({sh_ref})+{sh_sum})")
        return f"MIN({','.join(cands)})"

    ws_bridge.cell(row=26, column=1, value="Implied Price - Case A (No Conversion)").font = FONT_FORMULA
    ws_bridge.cell(row=26, column=2, value="=" + _tsm_min_expr("B22", "B24")).number_format = FMT_PRICE

    ws_bridge.cell(row=27, column=1, value="Implied Price - Case B (If Converted)").font = FONT_FORMULA
    ws_bridge.cell(row=27, column=2, value="=IF(B10>0," + _tsm_min_expr("B23", "B25") + ",B26)").number_format = FMT_PRICE

    ws_bridge.cell(row=28, column=1, value="Convertible Converted Flag (1=Yes, 0=No)").font = FONT_FORMULA
    ws_bridge.cell(row=28, column=2, value="=IF(AND(B10>0,B27>B11),1,0)").number_format = FMT_INT

    ws_bridge.cell(row=29, column=1, value="Total Debt in Final Equity Bridge").font = FONT_BOLD
    ws_bridge.cell(row=29, column=2, value="=IF(B28=1,B18,B18+B10)").number_format = FMT_CURR

    ws_bridge.cell(row=30, column=1, value="Final Implied Equity Value ($M)").font = FONT_BOLD
    ws_bridge.cell(row=30, column=2, value="=IF(B28=1,B23,B22)").number_format = FMT_CURR

    ws_bridge.cell(row=31, column=1, value="Final Implied Share Price ($)").font = FONT_BOLD
    ws_bridge.cell(row=31, column=2, value="=IF(B28=1,B27,B26)").number_format = FMT_PRICE

    ws_bridge.cell(row=32, column=1, value="Final Fully Diluted Shares (M)").font = FONT_BOLD
    ws_bridge.cell(row=32, column=2, value="=B30/B31").number_format = FMT_NUM

    # Net bridge adjustment ex-convertible for sensitivity table convenience:
    # NetBridgeNoConv = +Cash + EqInv - (NonConvDebt + ConvDebt) - Pref - NCI - Pension
    ws_bridge.cell(row=34, column=1, value="Net Bridge Adj (No Conversion)").font = FONT_FORMULA
    ws_bridge.cell(row=34, column=2, value="=B16+B17-(B18+B10)-B19-B20-B21").number_format = FMT_CURR
    ws_bridge.cell(row=35, column=1, value="Net Bridge Adj (With Conversion)").font = FONT_FORMULA
    ws_bridge.cell(row=35, column=2, value="=B16+B17-B18-B19-B20-B21").number_format = FMT_CURR
    _set_col_widths(ws_bridge, {1: 44, 2: 18, 3: 16, 4: 22})

    # ==========================================================================
    # SHEET 1: Summary (EXACT Canonical Output Cell Mapping!)
    # ==========================================================================
    ws_sum["A1"] = f"DCFEval Valuation Summary - {spec.company.company_name} ({spec.company.ticker_alias})"
    ws_sum["A1"].font = FONT_TITLE
    ws_sum["A2"] = f"Sector: {spec.company.sector} | Valuation Date: {spec.company.valuation_date} | Units: USD millions (except per-share & share counts)"
    ws_sum["A2"].font = Font(name="Calibri", size=9, italic=True, color="595959")

    # Section 1: WACC (Rows 4..10)
    _style_section_bar(ws_sum, 4, "1. Cost of Capital (WACC) Summary", 7)
    sum_wacc = [
        (5, "Peer Unlevered Beta", "=WACC_and_DCF!B22", FMT_NUM),
        (6, "Re-levered Target Beta", "=WACC_and_DCF!B23", FMT_NUM),
        (7, "Cost of Equity (Ke)", "=WACC_and_DCF!B24", FMT_PCT),
        (8, "Pre-Tax Cost of Debt (Kd)", "=WACC_and_DCF!B25", FMT_PCT),
        (9, "After-Tax Cost of Debt", "=WACC_and_DCF!B26", FMT_PCT),
        (10, "WACC", "=WACC_and_DCF!B27", FMT_PCT),
    ]
    for r, lbl, fml, fmt in sum_wacc:
        ws_sum.cell(row=r, column=1, value=lbl).font = FONT_BOLD if r == 10 else FONT_FORMULA
        c = ws_sum.cell(row=r, column=3, value=fml)
        c.font = FONT_BOLD if r == 10 else FONT_LINK
        c.number_format = fmt

    # Section 2: 5-Year Projections & Cash Flows (Rows 12..28)
    _style_section_bar(ws_sum, 12, "2. 5-Year Operating & Unlevered Free Cash Flow Projections ($M)", 7)
    ws_sum.cell(row=13, column=1, value="Metric").font = FONT_HEADER
    for idx_c, lbl in enumerate(["FY2024"] + f_years):
        c = ws_sum.cell(row=13, column=2 + idx_c, value=lbl)
        c.font = FONT_HEADER
        c.fill = FILL_SUBHEADER
        c.alignment = Alignment(horizontal="right")

    proj_links = [
        (14, "Consolidated Revenue", "Operating_and_NWC", 4),
        (15, "Gross Profit", "Operating_and_NWC", 5),
        (16, "EBITDA", "Operating_and_NWC", 11),
        (17, "D&A", "Operating_and_NWC", 15),
        (18, "EBIT", "Operating_and_NWC", 16),
        (19, "NOL Utilized", "Operating_and_NWC", 20),
        (20, "Cash Taxes", "Operating_and_NWC", 23),
        (21, "NOPAT", "Operating_and_NWC", 24),
        (22, "Stock-Based Compensation (Memo)", "Operating_and_NWC", 10),
        (23, "Capital Expenditures (CapEx)", "Operating_and_NWC", 12),
        (24, "Operating NWC", "Operating_and_NWC", 35),
        (25, "Change in Operating NWC (Delta NWC)", "Operating_and_NWC", 36),
        (26, "Full-Year Unlevered FCF", "WACC_and_DCF", 31),
        (27, "Discounted Cash Flow Base (Stub-Adjusted)", "WACC_and_DCF", 32),
        (28, "Present Value of UFCF", "WACC_and_DCF", 35),
    ]
    # FY2024 Base Operating NWC in B24
    c_b24 = ws_sum.cell(row=24, column=2, value="=Operating_and_NWC!B35")
    c_b24.font = FONT_LINK
    c_b24.number_format = FMT_CURR

    for r, lbl, sh, src_r in proj_links:
        ws_sum.cell(row=r, column=1, value=lbl).font = FONT_BOLD if r in (14, 16, 18, 21, 26, 28) else FONT_FORMULA
        for t in range(5):
            col = get_column_letter(3 + t)
            c = ws_sum.cell(row=r, column=3 + t, value=f"={sh}!{col}{src_r}")
            c.font = FONT_BOLD if r in (14, 26, 28) else FONT_LINK
            c.number_format = FMT_CURR

    # Section 3: Valuation & Equity Bridge (Rows 30..45)
    _style_section_bar(ws_sum, 30, "3. Enterprise Value, Equity Bridge & Implied Share Price", 7)
    sum_bridge = [
        (31, "Sum of PV of Forecast UFCF ($M)", "=SUM(C28:G28)", FMT_CURR),
        (32, "Terminal Value - Perpetuity Growth ($M)", "=WACC_and_DCF!B40", FMT_CURR),
        (33, "Terminal Value - Exit Multiple ($M)", "=WACC_and_DCF!B41", FMT_CURR),
        (34, "Blended Terminal Value ($M)", "=WACC_and_DCF!B42", FMT_CURR),
        (35, "Present Value of Terminal Value ($M)", "=WACC_and_DCF!B44", FMT_CURR),
        (36, "Implied Enterprise Value ($M)", "=C31+C35", FMT_CURR),
        (37, "(+) Unrestricted Cash & Marketable Securities ($M)", "=Bridge_and_Dilution!B16", FMT_CURR),
        (38, "(+) Equity Method Investments ($M)", "=Bridge_and_Dilution!B17", FMT_CURR),
        (39, "(-) Total Debt in Bridge ($M)", "=Bridge_and_Dilution!B29", FMT_CURR),
        (40, "(-) Preferred Stock ($M)", "=Bridge_and_Dilution!B19", FMT_CURR),
        (41, "(-) Non-Controlling Interest ($M)", "=Bridge_and_Dilution!B20", FMT_CURR),
        (42, "(-) After-Tax Unfunded Pension ($M)", "=Bridge_and_Dilution!B21", FMT_CURR),
        (43, "Implied Equity Value ($M)", "=C36+C37+C38-C39-C40-C41-C42", FMT_CURR),
        (44, "Fully Diluted Shares (M)", "=Bridge_and_Dilution!B32", FMT_NUM),
        (45, "Implied Share Price ($/share)", "=C43/C44", FMT_PRICE),
    ]
    for r, lbl, fml, fmt in sum_bridge:
        ws_sum.cell(row=r, column=1, value=lbl).font = FONT_BOLD if r in (36, 43, 45) else FONT_FORMULA
        c = ws_sum.cell(row=r, column=3, value=fml)
        c.font = FONT_BOLD if r in (36, 43, 45) else FONT_LINK
        c.number_format = fmt
        if r in (36, 43, 45):
            c.fill = FILL_HIGHLIGHT
            c.border = TOTAL_BORDER

    # Section 4: 5x5 Dynamic Sensitivity Table (Rows 47..53, Grid in C49:G53)
    col_axis_label = (
        "Terminal Growth Rate (g)" if feat.sensitivity_col_param == "terminal_growth" else "Exit Multiple (x)"
    )
    _style_section_bar(ws_sum, 47, f"4. Implied Share Price Sensitivity: WACC (Rows) vs. {col_axis_label} (Cols)", 7)
    ws_sum.cell(row=48, column=2, value="WACC \\ Param").font = FONT_HEADER
    for c_i, val in enumerate(cap.sens_col_values):
        cell = ws_sum.cell(row=48, column=3 + c_i, value=val)
        cell.font = FONT_HEADER
        cell.fill = FILL_SUBHEADER
        cell.number_format = FMT_PCT if feat.sensitivity_col_param == "terminal_growth" else FMT_MULT

    for r_i, w_off in enumerate(cap.sens_wacc_offsets):
        r = 49 + r_i
        w_cell = ws_sum.cell(row=r, column=2, value=f"=$C$10+({w_off})")
        w_cell.font = FONT_HEADER
        w_cell.fill = FILL_SUBHEADER
        w_cell.number_format = FMT_PCT

        for c_i in range(5):
            col_ltr = get_column_letter(3 + c_i)
            w_ref = f"$B{r}"
            p_ref = f"{col_ltr}$48"
            # Dynamic PV of UFCF at WACC = w_ref
            pv_cf_expr = "+".join(
                f"(WACC_and_DCF!${get_column_letter(3+t)}$32/((1+{w_ref})^WACC_and_DCF!${get_column_letter(3+t)}$33))"
                for t in range(5)
            )
            if feat.sensitivity_col_param == "terminal_growth":
                g_expr = p_ref
                m_expr = "Assumptions!$B$14"
            else:
                g_expr = "Assumptions!$B$13"
                m_expr = p_ref

            tv_pgm_expr = f"(WACC_and_DCF!$G$31*(1+{g_expr})/({w_ref}-{g_expr}))"
            tv_mult_expr = f"({tv_metric_ref}*{m_expr})"
            tv_blend_expr = f"(Assumptions!$B$15*{tv_pgm_expr}+(1-Assumptions!$B$15)*{tv_mult_expr})"
            ev_expr = f"({pv_cf_expr}+{tv_blend_expr}/((1+{w_ref})^WACC_and_DCF!$B$43))"

            eq_no_conv = f"({ev_expr}+Bridge_and_Dilution!$B$34)"
            p_no_conv_expr = _tsm_min_expr(eq_no_conv, "Bridge_and_Dilution!$B$24", "Bridge_and_Dilution!")

            if conv_face > 0:
                eq_conv = f"({ev_expr}+Bridge_and_Dilution!$B$35)"
                p_conv_expr = _tsm_min_expr(eq_conv, "Bridge_and_Dilution!$B$25", "Bridge_and_Dilution!")
                # Theorem: exact If-Converted + TSM equilibrium is literally MIN(P_no_conv, P_conv)!
                cell_formula = f"=MIN({p_no_conv_expr},{p_conv_expr})"
            else:
                cell_formula = f"={p_no_conv_expr}"

            sc = ws_sum.cell(row=r, column=3 + c_i, value=cell_formula)
            sc.font = FONT_BOLD if (r_i == 2 and c_i == 2) else FONT_FORMULA
            sc.number_format = FMT_PRICE
            if r_i == 2 and c_i == 2:
                sc.fill = FILL_HIGHLIGHT

    _set_col_widths(ws_sum, {1: 46, 2: 14, 3: 15, 4: 15, 5: 15, 6: 15, 7: 15})

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path
