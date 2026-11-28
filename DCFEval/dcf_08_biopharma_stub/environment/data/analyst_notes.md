# Analyst Data Room Memo — Helios Therapeutics Group (HLTG)

**Sector:** Biopharma
**Valuation Date:** 2025-09-30
**Reporting Currency & Units:** USD millions (except per-share prices in USD and share counts in millions)

## Company Overview
Commercial-stage specialty biopharma valued as of September 30, 2025 (Q4 stub period) with 3-component WACC including preferred equity and multi-product segments.

## Important Accounting & Footnote Disclosures

1. **Cost Structure Convention (D&A and SBC):**
   - Historical and projected `COGS`, `SG&A`, and `R&D` are reported **excluding Depreciation & Amortization (D&A)**. Accordingly, `EBITDA = Gross Profit - SG&A - R&D` and `EBIT = EBITDA - D&A`.
   - Stock-Based Compensation (`SBC`) is **already embedded inside reported SG&A and R&D** (and disclosed separately as a memo line).
   - **Valuation Policy on SBC:** Standard non-cash convention applies. **ADD BACK SBC** when calculating Unlevered Free Cash Flow (`UFCF = NOPAT + D&A + SBC - CapEx - Delta NWC`).

2. **One-Time Restructuring Charges in Historical SG&A:**
   - Reported SG&A in `income_statement.csv` includes non-recurring plant/workforce restructuring charges (`One_Time_Restructuring` memo row: FY2023 = $329.36M, FY2024 = $382.06M).
   - Forecast SG&A % of revenue assumptions are already specified on a **normalized, recurring basis** (no restructuring recurs in FY2025E–FY2029E).

3. **Balance Sheet Classification Notes (FY2024 Ending):**
   - **Cash vs. Restricted Cash:** `Cash & Cash Equivalents` ($2538.01M) and `Marketable Securities` ($945.06M) are unrestricted and freely available. `Restricted Cash` ($218.00M) is pledged as collateral under operational guarantees and **MUST BE EXCLUDED** from both Operating NWC and the Enterprise-to-Equity Value cash add-back.
   - **Short-Term Debt:** `Short-Term Debt & Current Portion of LT Debt` ($503.40M) is a financing liability: **EXCLUDE** from Operating NWC and **INCLUDE** in Total Debt in the EV-to-Equity bridge.
   - **Finance Leases:** `Finance Lease Liabilities` ($409.70M) are debt-like obligations and **MUST BE INCLUDED** in Total Debt.

