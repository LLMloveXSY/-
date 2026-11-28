# Analyst Data Room Memo — NordStar Commerce Platform (NSCP)

**Sector:** Global E-Commerce
**Valuation Date:** 2025-06-30
**Reporting Currency & Units:** USD millions (except per-share prices in USD and share counts in millions)

## Company Overview
Cross-border marketplace with EUR international division, historical restructuring normalization, NOL 80% carryforward cap, negative NWC dynamics, and June 30 mid-year stub discounting.

## Important Accounting & Footnote Disclosures

1. **Cost Structure Convention (D&A and SBC):**
   - Historical and projected `COGS`, `SG&A`, and `R&D` are reported **excluding Depreciation & Amortization (D&A)**. Accordingly, `EBITDA = Gross Profit - SG&A - R&D` and `EBIT = EBITDA - D&A`.
   - Stock-Based Compensation (`SBC`) is **already embedded inside reported SG&A and R&D** (and disclosed separately as a memo line).
   - **Valuation Policy on SBC:** Investment committee policy treats SBC as a **true economic dilution/cash-equivalent operating cost**. Therefore, **DO NOT add back SBC** when calculating Unlevered Free Cash Flow (`UFCF = NOPAT + D&A - CapEx - Delta NWC`).

2. **One-Time Restructuring Charges in Historical SG&A:**
   - Reported SG&A in `income_statement.csv` includes non-recurring plant/workforce restructuring charges (`One_Time_Restructuring` memo row: FY2023 = $540.38M, FY2024 = $713.12M).
   - Forecast SG&A % of revenue assumptions are already specified on a **normalized, recurring basis** (no restructuring recurs in FY2025E–FY2029E).

3. **Balance Sheet Classification Notes (FY2024 Ending):**
   - **Cash vs. Restricted Cash:** `Cash & Cash Equivalents` ($4473.44M) and `Marketable Securities` ($1066.82M) are unrestricted and freely available. `Restricted Cash` ($827.00M) is pledged as collateral under operational guarantees and **MUST BE EXCLUDED** from both Operating NWC and the Enterprise-to-Equity Value cash add-back.
   - **Short-Term Debt:** `Short-Term Debt & Current Portion of LT Debt` ($917.30M) is a financing liability: **EXCLUDE** from Operating NWC and **INCLUDE** in Total Debt in the EV-to-Equity bridge.
   - **Finance Leases:** `Finance Lease Liabilities` ($768.20M) are debt-like obligations and **MUST BE INCLUDED** in Total Debt.
   - **Equity Method Investments:** Non-controlling minority stakes in unconsolidated affiliates carried at $1053.90M are non-operating assets and should be **ADDED** in the EV-to-Equity bridge.

4. **Net Operating Loss (NOL) Carryforward Schedule:**
   - As of FY2024 year-end, the company holds **$5079.10M** of federal NOL carryforwards subject to the post-TCJA **80% taxable income utilization limit**.
   - In any forecast year with `EBIT <= 0`: Cash Taxes = `0`, NOL Utilized = `0`, and `Ending NOL = Beginning NOL + |EBIT|`.
   - In any forecast year with `EBIT > 0`: `NOL Utilized = MIN(Beginning NOL, 0.80 * EBIT)`, `Taxable EBIT = EBIT - NOL Utilized`, `Cash Taxes = Taxable EBIT * Tax Rate`, and `Ending NOL = Beginning NOL - NOL Utilized`.
   - `NOPAT = EBIT - Cash Taxes`.
