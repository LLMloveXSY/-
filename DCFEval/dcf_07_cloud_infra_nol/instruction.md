# DCF Valuation Modeling Task: Hyperion Data Infrastructure (HYDI)

## 1. Objective & Workspace Rules

You are tasked with building a complete, institutional-grade, **100% formula-driven** Discounted Cash Flow (DCF) valuation workbook **from scratch** for **Hyperion Data Infrastructure (HYDI)** as of **2024-12-31**.

- **Blank Workbook Requirement:** No Excel template or formula skeleton is provided. You must create `/app/output.xlsx` from scratch and **freely design** all supporting tabs/schedules (e.g., Assumptions, Revenue Build, Operating Model, NWC, PP&E/D&A, WACC, DCF, Bridge & Dilution).
- **Dynamic Formula Requirement:** Every calculated output cell must be driven by **live Excel formulas** (standard Excel functions compatible with Excel & LibreOffice Calc; **no hardcoded calculated numbers** and **zero `#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, `#N/A`, `#NUM!` errors anywhere in the workbook**).
- **Output Contract:** Your workbook MUST contain a sheet named exactly **`Summary`** populating the exact output cell coordinates listed in **Section 5** below.

### Raw Data Room Files (in `/app/data/`)
- `/app/data/income_statement.csv` — 3-year historical Income Statement (FY2022–FY2024)
- `/app/data/balance_sheet.csv` — 3-year historical Balance Sheet (FY2022–FY2024)
- `/app/data/cash_flow.csv` — 3-year historical Cash Flow Statement (FY2022–FY2024)
- `/app/data/revenue_drivers.json` — Historical segment/driver baselines & forecast assumptions
- `/app/data/peer_comps.csv` — Comparable public companies for Bottom-Up Beta / WACC
- `/app/data/capital_structure.json` — Debt tranches, shares, RSUs, options, and convertible terms
- `/app/data/analyst_notes.md` — Critical accounting policies and footnote disclosures (**read carefully!**)

**Units:** All monetary values are in **USD millions** except per-share dollar figures (USD/share) and share counts (millions of shares). Percentages/rates must be stored as decimals (e.g., `0.085` for `8.50%`).

---

## 2. Forecast & Operating Assumptions (FY2025E – FY2029E)

### 2.1 Revenue & Gross Profit Build (`saas_drivers`)
Core SaaS Revenue is built from FY2024 Core Revenue using Net Revenue Retention (`NRR`) on prior-year revenue plus new customer additions (`New Customers (k) * New ARPU (USD) / 1000` in USD millions):
`Core_Rev_t = Core_Rev_{t-1} * NRR_t + (New_Customers_k_t * New_ARPU_USD_t) / 1000`.
All exact annual inputs (`annual_nrr`, `annual_new_customers_k`, `new_customer_arpu_usd`, `forecast_gm`) are in `/app/data/revenue_drivers.json`.


### 2.2 Operating Expenses, CapEx, D&A, NWC & Tax Assumptions

`COGS = Consolidated Revenue - Consolidated Gross Profit` (excludes D&A). `SG&A` and `R&D` include SBC and exclude D&A. `Total OpEx = SG&A + R&D`. `EBITDA = Gross Profit - Total OpEx`. `EBIT = EBITDA - D&A`.

| Assumption | FY2025E | FY2026E | FY2027E | FY2028E | FY2029E |
| :--- | ---: | ---: | ---: | ---: | ---: |
| SG&A (% of Rev, incl. SBC) | 37.85% | 34.45% | 31.05% | 27.65% | 24.25% |
| R&D (% of Rev, incl. SBC) | 25.85% | 23.85% | 21.85% | 19.85% | 17.85% |
| SBC Memo (% of Rev, inside OpEx) | 15.00% | 14.70% | 14.40% | 14.10% | 13.80% |
| CapEx (% of Rev) | 9.50% | 9.30% | 9.10% | 8.90% | 8.70% |
| Existing PP&E D&A Runoff ($M) | 167.83 | 145.94 | 124.05 | 102.16 | 80.26 |
| DSO (Days of Revenue, 365-day yr) | 76.0 | 75.5 | 75.0 | 74.5 | 74.0 |
| DIO (Days of COGS, 365-day yr) | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| Prepaid & Other CA (% of Rev) | 2.14% | 2.14% | 2.14% | 2.14% | 2.14% |
| DPO (Days of COGS, 365-day yr) | 48.0 | 48.5 | 49.0 | 49.5 | 50.0 |
| Deferred Revenue (% of Rev) | 47.74% | 47.94% | 48.14% | 48.34% | 48.54% |
| Accrued Expenses (% of Total OpEx) | 15.36% | 15.36% | 15.36% | 15.36% | 15.36% |
| Effective Cash Tax Rate | 25.00% | 25.00% | 25.00% | 25.00% | 25.00% |

- **PP&E Depreciation Waterfall Rule:** `Total D&A_t = Existing_PP&E_DA_t + New_CapEx_DA_t`. Each forecast year's new CapEx depreciates straight-line over **7 years**, with a **full-year convention (1.0x annual depreciation starting in the year placed in service)**.
- **SBC Policy:** Treat SBC as a **real economic expense (DO NOT add back SBC to UFCF)**: `UFCF = NOPAT + D&A - CapEx - Delta_NWC`.
- **Operating NWC Definition:** `Operating NWC = (AR + Inventory + Prepaid & Other CA) - (AP + Deferred Revenue + Accrued Expenses)`. Exclude Cash, Marketable Securities, Restricted Cash, and Short-Term Debt / CPLTD. `Delta_NWC_t = NWC_t - NWC_{t-1}` (where `FY2024` base `NWC_0` is computed from `balance_sheet.csv`).
- **Tax & NOL Carryforward Rule:** Beginning FY2024 NOL balance = **$453.20M**. When `EBIT <= 0`, `Cash Taxes = 0`, `NOL Utilized = 0`, and `Ending NOL = Beg NOL + (-EBIT)`. When `EBIT > 0`, `NOL Utilized = MIN(Beg NOL, 0.80 * EBIT)`, `Cash Taxes = (EBIT - NOL Utilized) * Tax Rate`, `Ending NOL = Beg NOL - NOL Utilized`. `NOPAT = EBIT - Cash Taxes`.

---

## 3. WACC, Discounting & Terminal Value Conventions

1. **Bottom-Up Beta (Hamada Formula):**
   - From `/app/data/peer_comps.csv`, unlever each peer's equity beta using Total Debt / Market Cap: `Beta_U_i = Beta_E_i / (1 + (1 - Tax_i) * (Total_Debt_i / Market_Cap_i))`.
   - Take the **MEDIAN** of the 5 peers' unlevered betas.
   - Re-lever to target capital structure using `Marginal Tax Rate = 25.00%`:
     `Beta_L = Peer_Beta_U * (1 + (1 - Marginal_Tax_Rate) * (Target_Debt_Weight / Target_Equity_Weight))`.
2. **Cost of Equity (`Ke`):**
   - `Risk-Free Rate = 4.36%`, `ERP = 5.61%`, `Size Premium = 0.00%`, `Country Risk Premium = 0.00%`.
   - `Ke = Rf + Beta_L * ERP + Size_Premium + CRP`.
3. **Cost of Debt (`Kd`) & Target WACC:**
   - Compute `Pre-Tax Kd` as the **principal-weighted average Market YTM** across all debt tranches in `/app/data/capital_structure.json`.
   - `After-Tax Kd = Pre-Tax Kd * (1 - Marginal_Tax_Rate)`.
   - Target Capital Weights: Equity = `71.00%`, Debt = `29.00%`, Preferred = `0.00%`.
   - `WACC = w_e * Ke + w_d * AfterTax_Kd + w_p * Kp`.
4. **Discounting & Stub Period Convention:**
   - Valuation Date: **2024-12-31** → Year 1 Stub Fraction `f = 1.00`.
   - Year 1 Discounted Cash Flow = `f * Full_Year_UFCF_1`; Years 2–5 use full-year UFCF.
   - Discounting Convention: **mid_year**:
     - Year 1 discount period `t_1 = f / 2` (`0.500`); Years `k = 2..5` discount periods `t_k = f + (k - 1) - 0.5`.
   - **Terminal Value Discount Period:** ALWAYS discounted from the **end of Year 5**, i.e., `t_TV = f + 4 = 5.00` years (NEVER mid-year!).
5. **Terminal Value (`TV`):**
   - `TV_PGM = Full_Year_UFCF_5 * (1 + g) / (WACC - g)`, with `g = 2.50%`.
   - `TV_Exit_Multiple = FY2029E_EBITDA * 10.70x`.
   - `Blended_TV = 100% * TV_PGM + 0% * TV_Exit_Multiple`.
   - `PV_of_TV = Blended_TV / (1 + WACC)^(t_TV)`.
   - `Enterprise_Value = Sum(PV_of_UFCF) + PV_of_TV`.

---

## 4. Enterprise-to-Equity Bridge, Convertibles & Treasury Stock Method (TSM)

1. **Equity Bridge (from FY2024 Balance Sheet & `capital_structure.json`):**
   - `Implied Equity Value = EV + Unrestricted Cash & Marketable Securities + Equity Method Investments - Total Debt in Bridge - Preferred Stock - Non-Controlling Interest - After-Tax Unfunded Pension`.
   - Note: Report bridge deductions (`Total Debt`, `Preferred Stock`, `NCI`, `After-Tax Pension`) as **positive numbers** on `Summary` (`C39:C42`), and subtract them in `C43`. **Exclude Restricted Cash** from Cash!
   - `After-Tax Unfunded Pension = Pre_Tax_Unfunded_Pension * (1 - Marginal_Tax_Rate)`.
2. **Convertible Notes (If-Converted Method) & TSM Dilution:**
   - If convertible notes exist, test conversion: convert iff post-conversion Implied Share Price `> Conversion Price` (if converted, remove convertible principal from Total Debt in Bridge and add `Principal / Conversion Price` to shares).
   - Add unvested RSUs (`2.85M`) to basic shares (`111.90M`).
   - Apply the **Treasury Stock Method (TSM)** to all option tranches in `capital_structure.json`: include ONLY **in-the-money** tranches (`Strike < Implied Share Price`), with exact net dilution `n_i * (1 - Strike_i / Implied_Price)` (exact equilibrium `P = (EquityValue + sum_{ITM} n_i*K_i) / (BaseShares + sum_{ITM} n_i)`, which avoids circularity!).

---

## 5. Required Output Specification (`Summary` Sheet Cell Mapping)

You have full freedom to design all supporting worksheets, but `/app/output.xlsx` MUST include a worksheet named exactly **`Summary`** with the following exact cell mapping (every calculated cell must contain a dynamic Excel formula!):

### Section A: WACC Summary (Column `C`)
| Cell | Metric |
| :---: | :--- |
| `C5` | Peer Unlevered Beta |
| `C6` | Re-levered Target Beta |
| `C7` | Cost of Equity (`Ke`, decimal) |
| `C8` | Pre-Tax Cost of Debt (`Kd`, decimal) |
| `C9` | After-Tax Cost of Debt (decimal) |
| `C10` | WACC (decimal) |

### Section B: 5-Year Projections & Cash Flows (`B` = FY2024 Base where applicable; `C:G` = FY2025E–FY2029E)
| Row / Cells | Metric (USD millions) |
| :---: | :--- |
| `C14:G14` | Consolidated Revenue |
| `C15:G15` | Gross Profit |
| `C16:G16` | EBITDA |
| `C17:G17` | D&A |
| `C18:G18` | EBIT |
| `C19:G19` | NOL Utilized (0 if non-NOL) |
| `C20:G20` | Cash Taxes |
| `C21:G21` | NOPAT |
| `C22:G22` | Stock-Based Compensation (Memo) |
| `C23:G23` | Capital Expenditures (positive) |
| `B24`, `C24:G24` | Operating NWC (`B24` = FY2024 base NWC; `C24:G24` = FY2025E–FY2029E) |
| `C25:G25` | Change in Operating NWC (`NWC_t - NWC_{t-1}`) |
| `C26:G26` | Full-Year Unlevered FCF |
| `C27:G27` | Discounted Cash Flow Base (Year 1 scaled by stub fraction `f`) |
| `C28:G28` | Present Value of UFCF |

### Section C: Valuation & Equity Bridge (Column `C`)
| Cell | Metric |
| :---: | :--- |
| `C31` | Sum of PV of Forecast UFCF ($M) |
| `C32` | Terminal Value — Perpetuity Growth Method ($M) |
| `C33` | Terminal Value — Exit Multiple Method ($M) |
| `C34` | Blended Terminal Value ($M) |
| `C35` | Present Value of Terminal Value ($M) |
| `C36` | Implied Enterprise Value ($M) |
| `C37` | (+) Unrestricted Cash & Marketable Securities ($M) |
| `C38` | (+) Equity Method Investments ($M) |
| `C39` | (-) Total Debt in Bridge ($M, positive magnitude) |
| `C40` | (-) Preferred Stock ($M, positive magnitude) |
| `C41` | (-) Non-Controlling Interest ($M, positive magnitude) |
| `C42` | (-) After-Tax Unfunded Pension ($M, positive magnitude) |
| `C43` | Implied Equity Value ($M) |
| `C44` | Fully Diluted Shares (millions) |
| `C45` | Implied Share Price (USD/share) |

### Section D: 5×5 Dynamic Sensitivity Table (`C49:G53`, Implied Share Price in USD)
- **Row Headers (`B49:B53`):** Dynamic WACC offsets linked to Base WACC (`C10`): `WACC - 1.0%`, `WACC - 0.5%`, `WACC`, `WACC + 0.5%`, `WACC + 1.0%` (use exact `C10`, do not round!).
- **Column Headers (`C48:G48`):** 5 Terminal Growth Rates: `[0.02, 0.0225, 0.025, 0.0275, 0.03]`.
- **Grid (`C49:G53`):** 25 dynamic Excel formula cells computing the Implied Share Price (including exact TSM & convertible test!) for each `(WACC, Parameter)` pair. Avoid Excel `{=TABLE()}` array syntax; use standard Excel formulas that recalculate cleanly in LibreOffice Calc.

**Verification tip:** Before finishing, you can verify your formulas recalculate cleanly without errors using `libreoffice --headless --convert-to xlsx --outdir /tmp /app/output.xlsx` and inspecting the evaluated values in Python.