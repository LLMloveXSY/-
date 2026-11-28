# Analyst Data Room Memo — Veloce Mobility & Autonomy (VLMA)

**Sector:** Automotive Technology
**Valuation Date:** 2025-09-30
**Reporting Currency & Units:** USD millions (except per-share prices in USD and share counts in millions)

## Company Overview
Electric & autonomous vehicle systems manufacturer with EUR export unit, early-year NOL 80% tax shield, mid-year stub discounting, and in-the-money convertible notes requiring If-Converted dilution.

## Important Accounting & Footnote Disclosures

1. **Cost Structure Convention (D&A and SBC):**
   - Historical and projected `COGS`, `SG&A`, and `R&D` are reported **excluding Depreciation & Amortization (D&A)**. Accordingly, `EBITDA = Gross Profit - SG&A - R&D` and `EBIT = EBITDA - D&A`.
   - Stock-Based Compensation (`SBC`) is **already embedded inside reported SG&A and R&D** (and disclosed separately as a memo line).
   - **Valuation Policy on SBC:** Investment committee policy treats SBC as a **true economic dilution/cash-equivalent operating cost**. Therefore, **DO NOT add back SBC** when calculating Unlevered Free Cash Flow (`UFCF = NOPAT + D&A - CapEx - Delta NWC`).

2. **One-Time Restructuring Charges in Historical SG&A:**
   - Reported SG&A in `income_statement.csv` includes non-recurring plant/workforce restructuring charges (`One_Time_Restructuring` memo row: FY2023 = $460.14M, FY2024 = $612.76M).
   - Forecast SG&A % of revenue assumptions are already specified on a **normalized, recurring basis** (no restructuring recurs in FY2025E–FY2029E).

3. **Balance Sheet Classification Notes (FY2024 Ending):**
   - **Cash vs. Restricted Cash:** `Cash & Cash Equivalents` ($3132.48M) and `Marketable Securities` ($1966.27M) are unrestricted and freely available. `Restricted Cash` ($585.10M) is pledged as collateral under operational guarantees and **MUST BE EXCLUDED** from both Operating NWC and the Enterprise-to-Equity Value cash add-back.
   - **Short-Term Debt:** `Short-Term Debt & Current Portion of LT Debt` ($831.30M) is a financing liability: **EXCLUDE** from Operating NWC and **INCLUDE** in Total Debt in the EV-to-Equity bridge.
   - **Finance Leases:** `Finance Lease Liabilities` ($432.60M) are debt-like obligations and **MUST BE INCLUDED** in Total Debt.
   - **Unfunded Pension Liability:** Pre-tax unfunded defined-benefit pension obligation is $1356.80M. Since pension contributions are tax-deductible, deduct the **after-tax** amount `Unfunded Pension * (1 - Marginal Tax Rate)` in the EV-to-Equity bridge.
   - **Convertible Notes:** See `capital_structure.json` for Senior Convertible Notes terms (principal and conversion price). Evaluate conversion strictly under the **If-Converted Method**: convert into equity if and only if the post-conversion implied share price exceeds the conversion price (in which case remove the convertible principal from Total Debt in the bridge and add `Principal / Conversion Price` shares to diluted shares).

4. **Net Operating Loss (NOL) Carryforward Schedule:**
   - As of FY2024 year-end, the company holds **$5153.00M** of federal NOL carryforwards subject to the post-TCJA **80% taxable income utilization limit**.
   - In any forecast year with `EBIT <= 0`: Cash Taxes = `0`, NOL Utilized = `0`, and `Ending NOL = Beginning NOL + |EBIT|`.
   - In any forecast year with `EBIT > 0`: `NOL Utilized = MIN(Beginning NOL, 0.80 * EBIT)`, `Taxable EBIT = EBIT - NOL Utilized`, `Cash Taxes = Taxable EBIT * Tax Rate`, and `Ending NOL = Beginning NOL - NOL Utilized`.
   - `NOPAT = EBIT - Cash Taxes`.
