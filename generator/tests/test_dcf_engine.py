"""Unit tests for DCF solver invariants, TSM equilibrium, NOL cap, and accounting identities."""

from __future__ import annotations

import math

import pytest

from generator.dcf_engine import _solve_tsm_price_and_shares, solve_dcf
from generator.difficulty_sampler import generate_task_spec
from generator.schema import OptionTranche


def _tsm_fixed_point(equity_val: float, base_shares: float, tranches: list[OptionTranche]) -> float:
    """Reference iterative fixed-point TSM solver (100 iterations) to verify closed-form MIN."""
    p = equity_val / base_shares
    for _ in range(100):
        dil = base_shares
        for t in tranches:
            if t.strike_price < p:
                dil += t.shares_m * (1.0 - t.strike_price / p)
        p = equity_val / dil
    return p


def test_tsm_closed_form_matches_fixed_point_iteration():
    tranches = [
        OptionTranche(tranche_name="A", shares_m=3.5, strike_price=35.0),
        OptionTranche(tranche_name="B", shares_m=2.8, strike_price=62.5),
        OptionTranche(tranche_name="C", shares_m=4.0, strike_price=120.0),
    ]
    for eq in [4000.0, 7500.0, 12000.0, 22000.0]:
        p_closed, sh_closed, _ = _solve_tsm_price_and_shares(eq, 100.0, tranches)
        p_iter = _tsm_fixed_point(eq, 100.0, tranches)
        assert math.isclose(p_closed, p_iter, rel_tol=1e-10, abs_tol=1e-10)
        assert math.isclose(eq / sh_closed, p_closed, rel_tol=1e-11)


@pytest.mark.parametrize("idx", range(12))
def test_all_12_tasks_invariants_and_sensitivity_center(idx: int):
    spec = generate_task_spec(idx, base_seed=42, allow_network=False)
    gt = solve_dcf(spec)

    # 1. Historical Balance Sheet balances exactly every year
    for bs in spec.hist_balance:
        assert math.isclose(bs.total_assets, bs.total_liabilities + bs.total_equity, abs_tol=0.05)

    # 2. FY2024 Debt Tranches reconcile exactly to Balance Sheet debt lines
    bs24 = spec.hist_balance[-1]
    bs_total_debt = (
        bs24.short_term_debt_and_cpltd
        + bs24.long_term_debt
        + bs24.finance_lease_liabilities
        + bs24.convertible_notes_carrying
    )
    tranche_sum = sum(d.principal for d in spec.capital.debt_tranches)
    assert math.isclose(bs_total_debt, tranche_sum, abs_tol=0.05)

    # 3. Center of 5x5 sensitivity grid (index [2][2]) equals exact Base Implied Share Price
    assert math.isclose(gt.sensitivity_grid[2][2], gt.implied_share_price, rel_tol=1e-10)

    # 4. Monotonicity: higher WACC strictly decreases implied share price along every column
    for c in range(5):
        for r in range(4):
            assert gt.sensitivity_grid[r][c] > gt.sensitivity_grid[r + 1][c]

    # 5. Monotonicity: higher terminal growth or exit multiple strictly increases implied share price
    for r in range(5):
        for c in range(4):
            assert gt.sensitivity_grid[r][c] < gt.sensitivity_grid[r][c + 1]

    # 6. Terminal Value discount period is ALWAYS end of Year 5 (stub_fraction + 4.0)
    assert math.isclose(gt.tv_discount_period, spec.features.stub_fraction + 4.0, abs_tol=1e-12)
