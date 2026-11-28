# Analyst Data Room Memo — Crestline Home Retail Holdings (CLHR)

**Sector:** Specialty Retail
**Valuation Date:** 2024-12-31
**Reporting Currency & Units:** USD millions (except per-share prices in USD and share counts in millions)

## Company Overview
Multi-region specialty home improvement retailer with store count expansion, SSSG, historical restructuring charges, and finance leases.

## Important Accounting & Footnote Disclosures

1. **Cost Structure Convention (D&A and SBC):**
   - Historical and projected `COGS`, `SG&A`, and `R&D` are reported **excluding Depreciation & Amortization (D&A)**. Accordingly, `EBITDA = Gross Profit - SG&A - R&D` and `EBIT = EBITDA - D&A`.
   - Stock-Based Compensation (`SBC`) is **already embedded inside reported SG&A and R&D** (and disclosed separately as a memo line).
   - **Valuation Policy on SBC:** Standard non-cash convention applies. **ADD BACK SBC** when calculating Unlevered Free Cash Flow (`UFCF = NOPAT + D&A + SBC - CapEx - Delta NWC`).

2. **One-Time Restructuring Charges in Historical SG&A:**
   - Reported SG&A in `income_statement.csv` includes non-recurring plant/workforce restructuring charges (`One_Time_Restructuring` memo row: FY2023 = $465.84M, FY2024 = $782.15M).
   - Forecast SG&A % of revenue assumptions are already specified on a **normalized, recurring basis** (no restructuring recurs in FY2025E–FY2029E).

3. **Balance Sheet Classification Notes (FY2024 Ending):**
   - **Cash vs. Restricted Cash:** `Cash & Cash Equivalents` ($4749.96M) and `Marketable Securities` ($1512.49M) are unrestricted and freely available. `Restricted Cash` ($388.10M) is pledged as collateral under operational guarantees and **MUST BE EXCLUDED** from both Operating NWC and the Enterprise-to-Equity Value cash add-back.
   - **Short-Term Debt:** `Short-Term Debt & Current Portion of LT Debt` ($1107.10M) is a financing liability: **EXCLUDE** from Operating NWC and **INCLUDE** in Total Debt in the EV-to-Equity bridge.
   - **Finance Leases:** `Finance Lease Liabilities` ($671.40M) are debt-like obligations and **MUST BE INCLUDED** in Total Debt.

