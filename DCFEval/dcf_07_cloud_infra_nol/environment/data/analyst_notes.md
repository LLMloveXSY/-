# Analyst Data Room Memo — Hyperion Data Infrastructure (HYDI)

**Sector:** Cloud Infrastructure
**Valuation Date:** 2024-12-31
**Reporting Currency & Units:** USD millions (except per-share prices in USD and share counts in millions)

## Company Overview
High-growth cloud data platform transitioning from operating losses to profitability with TCJA 80% NOL carryforward utilization, PP&E waterfall, and non-addback SBC.

## Important Accounting & Footnote Disclosures

1. **Cost Structure Convention (D&A and SBC):**
   - Historical and projected `COGS`, `SG&A`, and `R&D` are reported **excluding Depreciation & Amortization (D&A)**. Accordingly, `EBITDA = Gross Profit - SG&A - R&D` and `EBIT = EBITDA - D&A`.
   - Stock-Based Compensation (`SBC`) is **already embedded inside reported SG&A and R&D** (and disclosed separately as a memo line).
   - **Valuation Policy on SBC:** Investment committee policy treats SBC as a **true economic dilution/cash-equivalent operating cost**. Therefore, **DO NOT add back SBC** when calculating Unlevered Free Cash Flow (`UFCF = NOPAT + D&A - CapEx - Delta NWC`).


3. **Balance Sheet Classification Notes (FY2024 Ending):**
   - **Cash vs. Restricted Cash:** `Cash & Cash Equivalents` ($359.73M) and `Marketable Securities` ($245.22M) are unrestricted and freely available. `Restricted Cash` ($92.50M) is pledged as collateral under operational guarantees and **MUST BE EXCLUDED** from both Operating NWC and the Enterprise-to-Equity Value cash add-back.
   - **Short-Term Debt:** `Short-Term Debt & Current Portion of LT Debt` ($26.00M) is a financing liability: **EXCLUDE** from Operating NWC and **INCLUDE** in Total Debt in the EV-to-Equity bridge.
   - **Finance Leases:** `Finance Lease Liabilities` ($25.70M) are debt-like obligations and **MUST BE INCLUDED** in Total Debt.

4. **Net Operating Loss (NOL) Carryforward Schedule:**
   - As of FY2024 year-end, the company holds **$453.20M** of federal NOL carryforwards subject to the post-TCJA **80% taxable income utilization limit**.
   - In any forecast year with `EBIT <= 0`: Cash Taxes = `0`, NOL Utilized = `0`, and `Ending NOL = Beginning NOL + |EBIT|`.
   - In any forecast year with `EBIT > 0`: `NOL Utilized = MIN(Beginning NOL, 0.80 * EBIT)`, `Taxable EBIT = EBIT - NOL Utilized`, `Cash Taxes = Taxable EBIT * Tax Rate`, and `Ending NOL = Beginning NOL - NOL Utilized`.
   - `NOPAT = EBIT - Cash Taxes`.
