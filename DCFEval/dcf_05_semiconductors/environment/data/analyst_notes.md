# Analyst Data Room Memo — Kestrel Wafer Systems Inc. (KWSI)

**Sector:** Semiconductors
**Valuation Date:** 2024-12-31
**Reporting Currency & Units:** USD millions (except per-share prices in USD and share counts in millions)

## Company Overview
Precision semiconductor lithography and metrology toolmaker with 3 business segments, half-year CapEx depreciation waterfall, and multi-tranche TSM options.

## Important Accounting & Footnote Disclosures

1. **Cost Structure Convention (D&A and SBC):**
   - Historical and projected `COGS`, `SG&A`, and `R&D` are reported **excluding Depreciation & Amortization (D&A)**. Accordingly, `EBITDA = Gross Profit - SG&A - R&D` and `EBIT = EBITDA - D&A`.
   - Stock-Based Compensation (`SBC`) is **already embedded inside reported SG&A and R&D** (and disclosed separately as a memo line).
   - **Valuation Policy on SBC:** Investment committee policy treats SBC as a **true economic dilution/cash-equivalent operating cost**. Therefore, **DO NOT add back SBC** when calculating Unlevered Free Cash Flow (`UFCF = NOPAT + D&A - CapEx - Delta NWC`).

2. **One-Time Restructuring Charges in Historical SG&A:**
   - Reported SG&A in `income_statement.csv` includes non-recurring plant/workforce restructuring charges (`One_Time_Restructuring` memo row: FY2023 = $547.61M, FY2024 = $611.22M).
   - Forecast SG&A % of revenue assumptions are already specified on a **normalized, recurring basis** (no restructuring recurs in FY2025E–FY2029E).

3. **Balance Sheet Classification Notes (FY2024 Ending):**
   - **Cash vs. Restricted Cash:** `Cash & Cash Equivalents` ($4618.17M) and `Marketable Securities` ($1976.02M) are unrestricted and freely available. `Restricted Cash` ($413.40M) is pledged as collateral under operational guarantees and **MUST BE EXCLUDED** from both Operating NWC and the Enterprise-to-Equity Value cash add-back.
   - **Short-Term Debt:** `Short-Term Debt & Current Portion of LT Debt` ($544.40M) is a financing liability: **EXCLUDE** from Operating NWC and **INCLUDE** in Total Debt in the EV-to-Equity bridge.
   - **Finance Leases:** `Finance Lease Liabilities` ($448.30M) are debt-like obligations and **MUST BE INCLUDED** in Total Debt.
   - **Equity Method Investments:** Non-controlling minority stakes in unconsolidated affiliates carried at $1710.10M are non-operating assets and should be **ADDED** in the EV-to-Equity bridge.

