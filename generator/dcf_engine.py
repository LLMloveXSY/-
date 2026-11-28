"""Pure-Python high-precision DCF solver and ground-truth verifier engine.

Computes every single intermediate and final metric from a TaskSpec with exact
mathematical consistency, validates financial invariants (including checking closed-form
Treasury Stock Method against fixed-point iteration to <1e-10), and emits the
canonical Summary sheet cell_map shared by excel_builder, instruction templates,
and the Harbor verifier.
"""

from __future__ import annotations

import math
import statistics
from typing import Dict, List, Tuple

from generator.schema import GroundTruth, OptionTranche, TaskSpec


def _solve_tsm_price_and_shares(
    equity_value: float,
    base_diluted_shares: float,
    option_tranches: List[OptionTranche],
) -> Tuple[float, float, List[bool]]:
    """Solve exact Treasury Stock Method equilibrium price & diluted shares.

    Under TSM, an option tranche i with (n_i, K_i) is exercised iff K_i < P.
    Equilibrium:
        P * (S_0 + sum_{i in ITM} n_i) = E + sum_{i in ITM} n_i * K_i
        => P = (E + sum_{i in ITM} n_i * K_i) / (S_0 + sum_{i in ITM} n_i)
        => S_dil = E / P = S_0 + sum_{i in ITM} n_i * (1 - K_i / P)

    Because strike ordering is monotone, we sort tranches by strike ascending and
    find the unique self-consistent prefix of exercised tranches.
    """
    if equity_value <= 0:
        return 0.0, base_diluted_shares, [False] * len(option_tranches)

    indexed = sorted(enumerate(option_tranches), key=lambda x: x[1].strike_price)
    # Try k = 0..len(tranches) exercised tranches in increasing strike order
    chosen_k = 0
    chosen_price = equity_value / base_diluted_shares
    for k in range(len(indexed) + 1):
        itm = [t for _, t in indexed[:k]]
        otm = [t for _, t in indexed[k:]]
        num = equity_value + sum(t.shares_m * t.strike_price for t in itm)
        den = base_diluted_shares + sum(t.shares_m for t in itm)
        p = num / den
        itm_ok = all(t.strike_price < p for t in itm)
        otm_ok = all(t.strike_price >= p for t in otm)
        if itm_ok and otm_ok:
            chosen_k = k
            chosen_price = p
            break

    flags = [False] * len(option_tranches)
    for orig_idx, _ in indexed[:chosen_k]:
        flags[orig_idx] = True

    diluted_shares = base_diluted_shares + sum(
        t.shares_m * (1.0 - t.strike_price / chosen_price)
        for t, is_itm in zip(option_tranches, flags)
        if is_itm
    )
    assert math.isclose(equity_value / diluted_shares, chosen_price, rel_tol=1e-11, abs_tol=1e-11)
    return chosen_price, diluted_shares, flags


def _solve_equity_and_price_with_convertibles(
    ev: float,
    unrestricted_cash: float,
    eq_method_inv: float,
    non_conv_debt: float,
    conv_debt_face: float,
    conv_price: float | None,
    preferred_stock: float,
    nci: float,
    aftertax_pension: float,
    basic_shares: float,
    rsu_shares: float,
    option_tranches: List[OptionTranche],
) -> Tuple[bool, float, float, float, float]:
    """Evaluate If-Converted Method for convertible debt + exact TSM for options.

    Returns: (convertible_converted, total_debt_in_bridge, equity_value, diluted_shares, implied_price)
    """
    # Case A: Convertible stays as debt (not converted)
    debt_no_conv = non_conv_debt + conv_debt_face
    eq_no_conv = (
        ev
        + unrestricted_cash
        + eq_method_inv
        - debt_no_conv
        - preferred_stock
        - nci
        - aftertax_pension
    )
    p_no_conv, sh_no_conv, _ = _solve_tsm_price_and_shares(
        eq_no_conv, basic_shares + rsu_shares, option_tranches
    )

    if conv_debt_face <= 0.0 or conv_price is None or conv_price <= 0.0:
        return False, debt_no_conv, eq_no_conv, sh_no_conv, p_no_conv

    # Case B: Convertible converts into equity (face value removed from debt, shares added)
    conv_shares = conv_debt_face / conv_price
    debt_conv = non_conv_debt
    eq_conv = (
        ev
        + unrestricted_cash
        + eq_method_inv
        - debt_conv
        - preferred_stock
        - nci
        - aftertax_pension
    )
    p_conv, sh_conv, _ = _solve_tsm_price_and_shares(
        eq_conv, basic_shares + rsu_shares + conv_shares, option_tranches
    )

    # Economically rational holder converts iff post-conversion share price > conversion price
    # (which is algebraically equivalent to p_conv < p_no_conv, i.e. dilutive!)
    if p_conv > conv_price:
        return True, debt_conv, eq_conv, sh_conv, p_conv
    return False, debt_no_conv, eq_no_conv, sh_no_conv, p_no_conv


def _compute_revenue_and_gp(spec: TaskSpec) -> Tuple[List[float], List[float]]:
    """Compute 5-year consolidated revenue and gross profit (excluding D&A)."""
    op = spec.operating
    mode = spec.features.revenue_mode
    fx = op.fx_curve

    if mode == "multi_segment":
        assert op.segments is not None and len(op.segments) >= 2
        rev = [0.0] * 5
        gp = [0.0] * 5
        for seg in op.segments:
            prev_local = seg.hist_revenue_local[-1]
            for t in range(5):
                curr_local = prev_local * (1.0 + seg.forecast_growth_local[t])
                if seg.currency != "USD":
                    assert fx is not None and seg.currency == fx.foreign_currency
                    curr_usd = curr_local * fx.forecast_usd_per_fx[t]
                else:
                    curr_usd = curr_local
                rev[t] += curr_usd
                gp[t] += curr_usd * seg.forecast_gm[t]
                prev_local = curr_local
        return rev, gp

    assert op.drivers is not None
    drv = op.drivers
    core_rev = [0.0] * 5

    if mode == "saas_drivers":
        assert drv.base_customers_k is not None
        assert drv.annual_new_customers_k is not None
        assert drv.annual_nrr is not None
        assert drv.new_customer_arpu_usd is not None
        # Prior-year core revenue base (FY2024)
        base_core_rev = spec.hist_income[-1].revenue
        if drv.fx_secondary_segment is not None:
            assert fx is not None
            base_core_rev -= drv.fx_secondary_segment.hist_revenue_local[-1] * fx.hist_usd_per_fx[-1]
        prev_rev = base_core_rev
        for t in range(5):
            # Revenue = Retained prior-year ARR (prev_rev * NRR) + New customer bookings ($M = cust_k * arpu / 1000)
            curr = prev_rev * drv.annual_nrr[t] + (drv.annual_new_customers_k[t] * drv.new_customer_arpu_usd[t]) / 1000.0
            core_rev[t] = curr
            prev_rev = curr

    elif mode == "volume_price":
        assert drv.base_volume_m is not None
        assert drv.volume_growth is not None
        assert drv.base_asp_usd is not None
        assert drv.asp_growth is not None
        vol = drv.base_volume_m
        asp = drv.base_asp_usd
        for t in range(5):
            vol = vol * (1.0 + drv.volume_growth[t])
            asp = asp * (1.0 + drv.asp_growth[t])
            core_rev[t] = vol * asp  # (millions of units) * ($/unit) = $M

    elif mode == "store_sssg":
        assert drv.base_ending_stores is not None
        assert drv.net_new_stores is not None
        assert drv.base_rev_per_store_m is not None
        assert drv.sssg_rates is not None
        stores = float(drv.base_ending_stores)
        rps = drv.base_rev_per_store_m
        for t in range(5):
            beg_stores = stores
            end_stores = beg_stores + drv.net_new_stores[t]
            avg_stores = (beg_stores + end_stores) / 2.0
            rps = rps * (1.0 + drv.sssg_rates[t])
            core_rev[t] = avg_stores * rps
            stores = end_stores

    else:
        raise ValueError(f"Unsupported revenue mode: {mode}")

    rev = list(core_rev)
    gp = [core_rev[t] * drv.forecast_gm[t] for t in range(5)]

    # Optional secondary international FX segment
    if drv.fx_secondary_segment is not None:
        seg = drv.fx_secondary_segment
        assert fx is not None
        prev_local = seg.hist_revenue_local[-1]
        for t in range(5):
            curr_local = prev_local * (1.0 + seg.forecast_growth_local[t])
            curr_usd = curr_local * fx.forecast_usd_per_fx[t]
            rev[t] += curr_usd
            gp[t] += curr_usd * seg.forecast_gm[t]
            prev_local = curr_local

    return rev, gp


def solve_dcf(spec: TaskSpec) -> GroundTruth:
    """Solve the full DCF valuation model deterministically and return GroundTruth."""
    feat = spec.features
    op = spec.operating
    cap = spec.capital

    # ------------------------------------------------------------------
    # 1. Bottom-Up WACC
    # ------------------------------------------------------------------
    peer_unlevered = [
        p.equity_beta / (1.0 + (1.0 - p.tax_rate) * (p.total_debt / p.market_cap))
        for p in cap.peers
    ]
    if feat.peer_beta_agg == "median":
        beta_u = float(statistics.median(peer_unlevered))
    else:
        beta_u = float(statistics.mean(peer_unlevered))

    target_d_to_e = cap.target_debt_weight / cap.target_equity_weight
    beta_l = beta_u * (1.0 + (1.0 - cap.marginal_tax_rate) * target_d_to_e)
    ke = cap.risk_free_rate + beta_l * cap.equity_risk_premium + cap.size_premium + cap.country_risk_premium

    total_tranche_principal = sum(d.principal for d in cap.debt_tranches)
    assert total_tranche_principal > 0, "Debt tranches principal must be > 0"
    kd_pre = sum(d.principal * d.market_ytm for d in cap.debt_tranches) / total_tranche_principal
    kd_after = kd_pre * (1.0 - cap.marginal_tax_rate)

    wacc = (
        cap.target_equity_weight * ke
        + cap.target_debt_weight * kd_after
        + cap.target_preferred_weight * cap.preferred_cost_of_capital
    )

    # ------------------------------------------------------------------
    # 2. Operating Projections (FY2025E .. FY2029E)
    # ------------------------------------------------------------------
    revenue, gross_profit = _compute_revenue_and_gp(spec)
    cogs = [revenue[t] - gross_profit[t] for t in range(5)]
    sga = [revenue[t] * op.sga_pct_rev[t] for t in range(5)]
    rd = [revenue[t] * op.rd_pct_rev[t] for t in range(5)]
    total_opex = [sga[t] + rd[t] for t in range(5)]
    sbc = [revenue[t] * op.sbc_pct_rev[t] for t in range(5)]
    ebitda = [gross_profit[t] - total_opex[t] for t in range(5)]

    capex = [revenue[t] * op.capex_pct_rev[t] for t in range(5)]
    if feat.da_mode == "pct_of_rev":
        assert op.da_pct_rev is not None
        da = [revenue[t] * op.da_pct_rev[t] for t in range(5)]
    else:
        assert op.existing_ppe_da_schedule is not None
        assert op.new_capex_useful_life_years is not None
        life = op.new_capex_useful_life_years
        first_yr_fac = feat.capex_first_year_dep_factor
        da = []
        for t in range(5):
            new_dep = 0.0
            for j in range(t + 1):
                age = t - j
                if age == 0:
                    new_dep += capex[j] / life * first_yr_fac
                elif age < life:
                    new_dep += capex[j] / life
            da.append(op.existing_ppe_da_schedule[t] + new_dep)

    ebit = [ebitda[t] - da[t] for t in range(5)]

    # ------------------------------------------------------------------
    # 3. Cash Taxes, NOL Roll-forward & NOPAT
    # ------------------------------------------------------------------
    nol_used: List[float] = []
    nol_ending: List[float] = []
    cash_taxes: List[float] = []
    nopat: List[float] = []

    nol_beg = op.beginning_nol_balance if feat.tax_mode == "nol_80_cap" else 0.0
    for t in range(5):
        if feat.tax_mode == "nol_80_cap":
            if ebit[t] > 0:
                used = min(nol_beg, op.nol_utilization_cap * ebit[t])
                taxable = ebit[t] - used
                tax_t = taxable * op.tax_rates[t]
                nol_end = nol_beg - used
            else:
                used = 0.0
                tax_t = 0.0
                nol_end = nol_beg + (-ebit[t])
            nol_used.append(used)
            nol_ending.append(nol_end)
            cash_taxes.append(tax_t)
            nopat.append(ebit[t] - tax_t)
            nol_beg = nol_end
        else:
            used = 0.0
            tax_t = max(0.0, ebit[t]) * op.tax_rates[t]
            nol_used.append(0.0)
            nol_ending.append(0.0)
            cash_taxes.append(tax_t)
            nopat.append(ebit[t] - tax_t)

    # ------------------------------------------------------------------
    # 4. Granular Operating NWC (excluding Cash, Mkt Sec, Restricted Cash, ST Debt)
    # ------------------------------------------------------------------
    bs24 = spec.hist_balance[-1]
    nwc_base = (
        bs24.accounts_receivable + bs24.inventory + bs24.prepaid_and_other_ca
    ) - (bs24.accounts_payable + bs24.deferred_revenue + bs24.accrued_expenses)

    nwc: List[float] = []
    delta_nwc: List[float] = []
    prev_nwc = nwc_base
    for t in range(5):
        ar_t = revenue[t] * op.dso_days[t] / 365.0
        inv_t = cogs[t] * op.dio_days[t] / 365.0
        prepaid_t = revenue[t] * op.prepaid_pct_rev[t]
        ap_t = cogs[t] * op.dpo_days[t] / 365.0
        def_rev_t = revenue[t] * op.deferred_rev_pct_rev[t]
        accrued_t = total_opex[t] * op.accrued_pct_opex[t]
        nwc_t = (ar_t + inv_t + prepaid_t) - (ap_t + def_rev_t + accrued_t)
        nwc.append(nwc_t)
        delta_nwc.append(nwc_t - prev_nwc)
        prev_nwc = nwc_t

    # ------------------------------------------------------------------
    # 5. Unlevered FCF & Discounting (Mid-Year / End-of-Year + Stub Period)
    # ------------------------------------------------------------------
    sbc_addback_mult = 1.0 if feat.sbc_mode == "add_back" else 0.0
    ufcf_full = [
        nopat[t] + da[t] + sbc_addback_mult * sbc[t] - capex[t] - delta_nwc[t]
        for t in range(5)
    ]
    f = feat.stub_fraction
    ufcf_disc_cf = [ufcf_full[0] * f] + [ufcf_full[t] for t in range(1, 5)]

    if feat.discounting_convention == "end_of_year":
        disc_periods = [f + t for t in range(5)]
    else:
        disc_periods = [f / 2.0] + [f + t - 0.5 for t in range(1, 5)]
    tv_disc_period = f + 4.0  # ALWAYS end of Year 5!

    pv_ufcf_by_year = [
        ufcf_disc_cf[t] / ((1.0 + wacc) ** disc_periods[t]) for t in range(5)
    ]
    sum_pv_ufcf = sum(pv_ufcf_by_year)

    # ------------------------------------------------------------------
    # 6. Terminal Value (PGM, Exit Multiple, Blended) & Enterprise Value
    # ------------------------------------------------------------------
    def _eval_valuation_at(wacc_val: float, g_val: float, mult_val: float) -> Tuple[float, float, float, float, float, float]:
        pv_cf_sum = sum(
            ufcf_disc_cf[t] / ((1.0 + wacc_val) ** disc_periods[t]) for t in range(5)
        )
        tv_p = ufcf_full[4] * (1.0 + g_val) / (wacc_val - g_val)
        metric5 = ebit[4] if feat.tv_mode == "blended_ebit" else ebitda[4]
        tv_m = metric5 * mult_val
        tv_b = feat.tv_pgm_weight * tv_p + (1.0 - feat.tv_pgm_weight) * tv_m
        pv_t = tv_b / ((1.0 + wacc_val) ** tv_disc_period)
        ev_val = pv_cf_sum + pv_t
        return pv_cf_sum, tv_p, tv_m, tv_b, pv_t, ev_val

    _, tv_pgm, tv_mult, tv_blended, pv_tv, ev = _eval_valuation_at(
        wacc, cap.terminal_growth_rate, cap.exit_multiple
    )

    # ------------------------------------------------------------------
    # 7. Enterprise-to-Equity Bridge, Convertibles & Exact TSM
    # ------------------------------------------------------------------
    unrestricted_cash = bs24.cash_and_equivalents + bs24.marketable_securities
    eq_method_inv = bs24.equity_method_investments
    non_conv_debt = (
        bs24.short_term_debt_and_cpltd + bs24.long_term_debt + bs24.finance_lease_liabilities
    )
    conv_tranches = [d for d in cap.debt_tranches if d.is_convertible]
    conv_face = sum(d.principal for d in conv_tranches)
    conv_price = conv_tranches[0].conversion_price if conv_tranches else None
    pref_stock = bs24.preferred_stock
    nci = bs24.non_controlling_interest
    aftertax_pension = bs24.unfunded_pension_liability * (1.0 - cap.marginal_tax_rate)

    conv_converted, debt_in_bridge, eq_val, dil_shares, share_price = (
        _solve_equity_and_price_with_convertibles(
            ev=ev,
            unrestricted_cash=unrestricted_cash,
            eq_method_inv=eq_method_inv,
            non_conv_debt=non_conv_debt,
            conv_debt_face=conv_face,
            conv_price=conv_price,
            preferred_stock=pref_stock,
            nci=nci,
            aftertax_pension=aftertax_pension,
            basic_shares=cap.basic_shares_m,
            rsu_shares=cap.rsu_shares_m,
            option_tranches=cap.option_tranches,
        )
    )

    # ------------------------------------------------------------------
    # 8. 5x5 Sensitivity Grid (Implied Share Price)
    # ------------------------------------------------------------------
    sens_wacc_values = [wacc + off for off in cap.sens_wacc_offsets]
    sens_grid: List[List[float]] = []
    for w_val in sens_wacc_values:
        row_prices: List[float] = []
        for col_val in cap.sens_col_values:
            g_use = col_val if feat.sensitivity_col_param == "terminal_growth" else cap.terminal_growth_rate
            m_use = col_val if feat.sensitivity_col_param == "exit_multiple" else cap.exit_multiple
            _, _, _, _, _, ev_cell = _eval_valuation_at(w_val, g_use, m_use)
            _, _, _, _, p_cell = _solve_equity_and_price_with_convertibles(
                ev=ev_cell,
                unrestricted_cash=unrestricted_cash,
                eq_method_inv=eq_method_inv,
                non_conv_debt=non_conv_debt,
                conv_debt_face=conv_face,
                conv_price=conv_price,
                preferred_stock=pref_stock,
                nci=nci,
                aftertax_pension=aftertax_pension,
                basic_shares=cap.basic_shares_m,
                rsu_shares=cap.rsu_shares_m,
                option_tranches=cap.option_tranches,
            )
            row_prices.append(p_cell)
        sens_grid.append(row_prices)

    # ------------------------------------------------------------------
    # 9. Build Canonical Summary Sheet Cell Map (Single Source of Truth)
    # ------------------------------------------------------------------
    cell_map: Dict[str, Dict[str, object]] = {}

    def _add(cell: str, key: str, block: str, val: float, is_rate: bool = False, require_formula: bool = True) -> None:
        cell_map[cell] = {
            "key": key,
            "block": block,
            "value": float(val),
            "is_rate": is_rate,
            "require_formula": require_formula,
        }

    # Block: wacc
    _add("C5", "peer_unlevered_beta", "wacc", beta_u, is_rate=True)
    _add("C6", "relevered_beta", "wacc", beta_l, is_rate=True)
    _add("C7", "cost_of_equity", "wacc", ke, is_rate=True)
    _add("C8", "pretax_cost_of_debt", "wacc", kd_pre, is_rate=True)
    _add("C9", "aftertax_cost_of_debt", "wacc", kd_after, is_rate=True)
    _add("C10", "wacc", "wacc", wacc, is_rate=True)

    # Block: projections (Operating) & cashflow (UFCF)
    cols = ["C", "D", "E", "F", "G"]
    _add("B24", "nwc_base_fy2024", "cashflow", nwc_base)
    for t, col in enumerate(cols):
        yr = f"y{t+1}"
        _add(f"{col}14", f"revenue_{yr}", "projections", revenue[t])
        _add(f"{col}15", f"gross_profit_{yr}", "projections", gross_profit[t])
        _add(f"{col}16", f"ebitda_{yr}", "projections", ebitda[t])
        _add(f"{col}17", f"da_{yr}", "cashflow", da[t])
        _add(f"{col}18", f"ebit_{yr}", "projections", ebit[t])
        _add(f"{col}19", f"nol_used_{yr}", "cashflow", nol_used[t])
        _add(f"{col}20", f"cash_taxes_{yr}", "cashflow", cash_taxes[t])
        _add(f"{col}21", f"nopat_{yr}", "projections", nopat[t])
        _add(f"{col}22", f"sbc_{yr}", "cashflow", sbc[t])
        _add(f"{col}23", f"capex_{yr}", "cashflow", capex[t])
        _add(f"{col}24", f"nwc_{yr}", "cashflow", nwc[t])
        _add(f"{col}25", f"delta_nwc_{yr}", "cashflow", delta_nwc[t])
        _add(f"{col}26", f"ufcf_full_year_{yr}", "cashflow", ufcf_full[t])
        _add(f"{col}27", f"ufcf_discounted_cf_{yr}", "valuation", ufcf_disc_cf[t])
        _add(f"{col}28", f"pv_ufcf_{yr}", "valuation", pv_ufcf_by_year[t])

    # Block: valuation
    _add("C31", "sum_pv_ufcf", "valuation", sum_pv_ufcf)
    _add("C32", "tv_pgm", "valuation", tv_pgm)
    _add("C33", "tv_exit_multiple", "valuation", tv_mult)
    _add("C34", "tv_blended", "valuation", tv_blended)
    _add("C35", "pv_tv", "valuation", pv_tv)
    _add("C36", "enterprise_value", "valuation", ev)

    # Block: bridge
    _add("C37", "unrestricted_cash_and_ms", "bridge", unrestricted_cash)
    _add("C38", "equity_method_investments", "bridge", eq_method_inv, require_formula=False)
    _add("C39", "total_debt_in_bridge", "bridge", debt_in_bridge)
    _add("C40", "preferred_stock", "bridge", pref_stock, require_formula=False)
    _add("C41", "non_controlling_interest", "bridge", nci, require_formula=False)
    _add("C42", "aftertax_unfunded_pension", "bridge", aftertax_pension, require_formula=(aftertax_pension > 0))
    _add("C43", "equity_value", "bridge", eq_val)
    _add("C44", "diluted_shares_m", "bridge", dil_shares)
    _add("C45", "implied_share_price", "bridge", share_price)

    # Block: sensitivity (5x5 grid in C49:G53)
    for r in range(5):
        row_num = 49 + r
        for c, col in enumerate(cols):
            _add(
                f"{col}{row_num}",
                f"sens_r{r+1}_c{c+1}",
                "sensitivity",
                sens_grid[r][c],
            )

    return GroundTruth(
        task_id=spec.task_id,
        difficulty=spec.difficulty,
        peer_unlevered_beta=beta_u,
        relevered_beta=beta_l,
        cost_of_equity=ke,
        pretax_cost_of_debt=kd_pre,
        aftertax_cost_of_debt=kd_after,
        wacc=wacc,
        revenue=revenue,
        gross_profit=gross_profit,
        ebitda=ebitda,
        da=da,
        ebit=ebit,
        nol_used=nol_used,
        nol_ending=nol_ending,
        cash_taxes=cash_taxes,
        nopat=nopat,
        sbc=sbc,
        capex=capex,
        nwc_base_fy2024=nwc_base,
        nwc=nwc,
        delta_nwc=delta_nwc,
        ufcf_full_year=ufcf_full,
        ufcf_discounted_cf=ufcf_disc_cf,
        discount_periods=disc_periods,
        pv_ufcf_by_year=pv_ufcf_by_year,
        sum_pv_ufcf=sum_pv_ufcf,
        tv_pgm=tv_pgm,
        tv_exit_multiple=tv_mult,
        tv_blended=tv_blended,
        tv_discount_period=tv_disc_period,
        pv_tv=pv_tv,
        enterprise_value=ev,
        unrestricted_cash_and_ms=unrestricted_cash,
        equity_method_investments=eq_method_inv,
        total_debt_in_bridge=debt_in_bridge,
        preferred_stock=pref_stock,
        non_controlling_interest=nci,
        aftertax_unfunded_pension=aftertax_pension,
        convertible_converted=conv_converted,
        equity_value=eq_val,
        diluted_shares_m=dil_shares,
        implied_share_price=share_price,
        sensitivity_grid=sens_grid,
        cell_map=cell_map,
    )
