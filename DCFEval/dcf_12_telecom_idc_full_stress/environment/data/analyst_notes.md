# Analyst Data Room Memo — Atlas Fiber & Hyperscale REIT-OpCo (AFHO)

**Sector:** Telecom & Data Centers
**Valuation Date:** 2025-06-30
**Reporting Currency & Units:** USD millions (except per-share prices in USD and share counts in millions)

## Company Overview
Full-complexity integrated telecom & hyperscale data center operator combining 4 divisions (with GBP FX), restructuring normalization, half-year PP&E waterfall, step-change tax, 3-component WACC, June 30 mid-year stub, full EV bridge (pension, NCI, affiliates, restricted cash trap), out-of-the-money convertible bond test, and multi-tranche TSM.

## Important Accounting & Footnote Disclosures

1. **Cost Structure Convention (D&A and SBC):**
   - Historical and projected `COGS`, `SG&A`, and `R&D` are reported **excluding Depreciation & Amortization (D&A)**. Accordingly, `EBITDA = Gross Profit - SG&A - R&D` and `EBIT = EBITDA - D&A`.
   - Stock-Based Compensation (`SBC`) is **already embedded inside reported SG&A and R&D** (and disclosed separately as a memo line).
   - **Valuation Policy on SBC:** Standard non-cash convention applies. **ADD BACK SBC** when calculating Unlevered Free Cash Flow (`UFCF = NOPAT + D&A + SBC - CapEx - Delta NWC`).

2. **One-Time Restructuring Charges in Historical SG&A:**
   - Reported SG&A in `income_statement.csv` includes non-recurring plant/workforce restructuring charges (`One_Time_Restructuring` memo row: FY2023 = $18.43M, FY2024 = $20.56M).
   - Forecast SG&A % of revenue assumptions are already specified on a **normalized, recurring basis** (no restructuring recurs in FY2025E–FY2029E).

3. **Balance Sheet Classification Notes (FY2024 Ending):**
   - **Cash vs. Restricted Cash:** `Cash & Cash Equivalents` ($116.82M) and `Marketable Securities` ($30.50M) are unrestricted and freely available. `Restricted Cash` ($11.60M) is pledged as collateral under operational guarantees and **MUST BE EXCLUDED** from both Operating NWC and the Enterprise-to-Equity Value cash add-back.
   - **Short-Term Debt:** `Short-Term Debt & Current Portion of LT Debt` ($204.70M) is a financing liability: **EXCLUDE** from Operating NWC and **INCLUDE** in Total Debt in the EV-to-Equity bridge.
   - **Finance Leases:** `Finance Lease Liabilities` ($163.70M) are debt-like obligations and **MUST BE INCLUDED** in Total Debt.
   - **Equity Method Investments:** Non-controlling minority stakes in unconsolidated affiliates carried at $43.40M are non-operating assets and should be **ADDED** in the EV-to-Equity bridge.
   - **Unfunded Pension Liability:** Pre-tax unfunded defined-benefit pension obligation is $39.80M. Since pension contributions are tax-deductible, deduct the **after-tax** amount `Unfunded Pension * (1 - Marginal Tax Rate)` in the EV-to-Equity bridge.
   - **Convertible Notes:** See `capital_structure.json` for Senior Convertible Notes terms (principal and conversion price). Evaluate conversion strictly under the **If-Converted Method**: convert into equity if and only if the post-conversion implied share price exceeds the conversion price (in which case remove the convertible principal from Total Debt in the bridge and add `Principal / Conversion Price` shares to diluted shares).

