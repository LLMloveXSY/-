# DCF Valuation Modeling Task: Atlas Fiber & Hyperscale REIT-OpCo (AFHO)

## 1. Objective & Workspace Rules

You are tasked with building a complete, institutional-grade, **100% formula-driven** Discounted Cash Flow (DCF) valuation workbook **from scratch** for **Atlas Fiber & Hyperscale REIT-OpCo (AFHO)** as of **2025-06-30**.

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

### 2.1 Revenue & Gross Profit Build (`multi_segment`)
Model each business segment independently from its FY2024 local-currency revenue baseline (`revenue_drivers.json`), apply its annual local growth rate, translate any foreign-currency segment using the forecasted FX curve (`USD per 1 foreign unit`), and compute segment gross profit (`Segment USD Revenue * Segment Gross Margin`, excluding D&A). Sum across all segments for Consolidated Revenue and Consolidated Gross Profit.

| Segment | Currency | FY2024 Local Rev | FY2025E Growth | FY2026E Growth | FY2027E Growth | FY2028E Growth | FY2029E Growth |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Macro Towers US | USD | 283.97 | 9.17% | 8.38% | 6.55% | 5.30% | 4.94% |
| Hyperscale Data Centers | USD | 201.77 | 11.34% | 9.18% | 8.81% | 7.15% | 5.67% |
| Fiber Backhaul | USD | 149.46 | 12.74% | 11.40% | 10.04% | 8.71% | 7.47% |
| UK & EMEA Towers | GBP | 88.96 | 13.98% | 12.61% | 11.93% | 10.12% | 9.44% |

Segment Gross Margins (excl. D&A):

| Segment | FY2025E GM | FY2026E GM | FY2027E GM | FY2028E GM | FY2029E GM |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Macro Towers US | 66.63% | 66.83% | 67.03% | 67.23% | 67.43% |
| Hyperscale Data Centers | 73.63% | 73.83% | 74.03% | 74.23% | 74.43% |
| Fiber Backhaul | 72.63% | 72.83% | 73.03% | 73.23% | 73.43% |
| UK & EMEA Towers | 71.63% | 71.83% | 72.03% | 72.23% | 72.43% |

**FX Forecast Curve (`USD per 1 GBP`):**
- FY2025E: `1.250`, FY2026E: `1.240`, FY2027E: `1.230`, FY2028E: `1.220`, FY2029E: `1.210`.

### 2.2 Operating Expenses, CapEx, D&A, NWC & Tax Assumptions

`COGS = Consolidated Revenue - Consolidated Gross Profit` (excludes D&A). `SG&A` and `R&D` include SBC and exclude D&A. `Total OpEx = SG&A + R&D`. `EBITDA = Gross Profit - Total OpEx`. `EBIT = EBITDA - D&A`.

| Assumption | FY2025E | FY2026E | FY2027E | FY2028E | FY2029E |
| :--- | ---: | ---: | ---: | ---: | ---: |
| SG&A (% of Rev, incl. SBC) | 13.70% | 13.40% | 13.10% | 12.80% | 12.50% |
| R&D (% of Rev, incl. SBC) | 2.39% | 2.29% | 2.19% | 2.09% | 1.99% |
| SBC Memo (% of Rev, inside OpEx) | 2.00% | 1.70% | 1.40% | 1.10% | 0.80% |
| CapEx (% of Rev) | 18.00% | 17.80% | 17.60% | 17.40% | 17.20% |
| Existing PP&E D&A Runoff ($M) | 134.06 | 116.58 | 99.09 | 81.60 | 64.12 |
| DSO (Days of Revenue, 365-day yr) | 44.0 | 43.5 | 43.0 | 42.5 | 42.0 |
| DIO (Days of COGS, 365-day yr) | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| Prepaid & Other CA (% of Rev) | 1.94% | 1.94% | 1.94% | 1.94% | 1.94% |
| DPO (Days of COGS, 365-day yr) | 64.0 | 64.5 | 65.0 | 65.5 | 66.0 |
| Deferred Revenue (% of Rev) | 7.14% | 7.34% | 7.54% | 7.74% | 7.94% |
| Accrued Expenses (% of Total OpEx) | 19.47% | 19.47% | 19.47% | 19.47% | 19.47% |
| Effective Cash Tax Rate | 18.00% | 18.00% | 24.00% | 24.00% | 24.00% |

- **PP&E Depreciation Waterfall Rule:** `Total D&A_t = Existing_PP&E_DA_t + New_CapEx_DA_t`. Each forecast year's new CapEx depreciates straight-line over **7 years**, with a **half-year convention (0.5x annual depreciation in the year placed in service, 1.0x in subsequent years)**.
- **SBC Policy:** Treat SBC as a **non-cash expense (ADD BACK SBC to UFCF)**: `UFCF = NOPAT + D&A + SBC - CapEx - Delta_NWC`.
- **Operating NWC Definition:** `Operating NWC = (AR + Inventory + Prepaid & Other CA) - (AP + Deferred Revenue + Accrued Expenses)`. Exclude Cash, Marketable Securities, Restricted Cash, and Short-Term Debt / CPLTD. `Delta_NWC_t = NWC_t - NWC_{t-1}` (where `FY2024` base `NWC_0` is computed from `balance_sheet.csv`).
- **Tax Rule:** `Cash Taxes_t = MAX(0, EBIT_t) * Tax_Rate_t`, `NOL Utilized = 0`, `NOPAT_t = EBIT_t - Cash Taxes_t`.

---

## 3. WACC, Discounting & Terminal Value Conventions

1. **Bottom-Up Beta (Hamada Formula):**
   - From `/app/data/peer_comps.csv`, unlever each peer's equity beta using Total Debt / Market Cap: `Beta_U_i = Beta_E_i / (1 + (1 - Tax_i) * (Total_Debt_i / Market_Cap_i))`.
   - Take the **MEDIAN** of the 5 peers' unlevered betas.
   - Re-lever to target capital structure using `Marginal Tax Rate = 24.00%`:
     `Beta_L = Peer_Beta_U * (1 + (1 - Marginal_Tax_Rate) * (Target_Debt_Weight / Target_Equity_Weight))`.
2. **Cost of Equity (`Ke`):**
   - `Risk-Free Rate = 4.43%`, `ERP = 5.08%`, `Size Premium = 0.66%`, `Country Risk Premium = 0.72%`.
   - `Ke = Rf + Beta_L * ERP + Size_Premium + CRP`.
3. **Cost of Debt (`Kd`) & Target WACC:**
   - Compute `Pre-Tax Kd` as the **principal-weighted average Market YTM** across all debt tranches in `/app/data/capital_structure.json`.
   - `After-Tax Kd = Pre-Tax Kd * (1 - Marginal_Tax_Rate)`.
   - Target Capital Weights: Equity = `61.00%`, Debt = `33.00%`, Preferred = `6.00%` (`Kp = 7.07%`).
   - `WACC = w_e * Ke + w_d * AfterTax_Kd + w_p * Kp`.
4. **Discounting & Stub Period Convention:**
   - Valuation Date: **2025-06-30** → Year 1 Stub Fraction `f = 0.50`.
   - Year 1 Discounted Cash Flow = `f * Full_Year_UFCF_1`; Years 2–5 use full-year UFCF.
   - Discounting Convention: **mid_year**:
     - Year 1 discount period `t_1 = f / 2` (`0.250`); Years `k = 2..5` discount periods `t_k = f + (k - 1) - 0.5`.
   - **Terminal Value Discount Period:** ALWAYS discounted from the **end of Year 5**, i.e., `t_TV = f + 4 = 4.50` years (NEVER mid-year!).
5. **Terminal Value (`TV`):**
   - `TV_PGM = Full_Year_UFCF_5 * (1 + g) / (WACC - g)`, with `g = 2.75%`.
   - `TV_Exit_Multiple = FY2029E_EBITDA * 10.00x`.
   - `Blended_TV = 50% * TV_PGM + 50% * TV_Exit_Multiple`.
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
   - Add unvested RSUs (`1.61M`) to basic shares (`61.30M`).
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
- **Column Headers (`C48:G48`):** 5 Exit Multiples: `[9.0, 9.5, 10.0, 10.5, 11.0]`.
- **Grid (`C49:G53`):** 25 dynamic Excel formula cells computing the Implied Share Price (including exact TSM & convertible test!) for each `(WACC, Parameter)` pair. Avoid Excel `{=TABLE()}` array syntax; use standard Excel formulas that recalculate cleanly in LibreOffice Calc.

**Verification tip:** Before finishing, you can verify your formulas recalculate cleanly without errors using `libreoffice --headless --convert-to xlsx --outdir /tmp /app/output.xlsx` and inspecting the evaluated values in Python.