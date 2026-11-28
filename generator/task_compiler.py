"""Harbor Task Compiler: compiles a TaskSpec into a self-contained Harbor task folder.

Outputs for each task under <out_dir>/<task_id>/:
  - task.toml
  - instruction.md
  - environment/
      - Dockerfile
      - data/
          - income_statement.csv
          - balance_sheet.csv
          - cash_flow.csv
          - revenue_drivers.json
          - peer_comps.csv
          - capital_structure.json
          - analyst_notes.md
  - solution/
      - reference.xlsx
      - solve.sh
  - tests/
      - test.sh
      - verify_dcf.py
      - ground_truth.json
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import stat
from pathlib import Path
from typing import Any, Dict

from jinja2 import Environment, FileSystemLoader

from generator.dcf_engine import solve_dcf
from generator.excel_builder import build_reference_workbook
from generator.schema import GroundTruth, TaskSpec

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
VERIFIER_TEMPLATE_DIR = Path(__file__).resolve().parent / "verifier_template"


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _make_executable(path: Path) -> None:
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _export_raw_data_room(spec: TaskSpec, data_dir: Path, jinja_env: Environment) -> None:
    """Export raw financial statements and analyst notes (NO Excel templates!)."""
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. income_statement.csv
    is_fields = list(spec.hist_income[0].model_dump().keys())
    _write_csv(
        data_dir / "income_statement.csv",
        is_fields,
        [r.model_dump() for r in spec.hist_income],
    )

    # 2. balance_sheet.csv
    bs_fields = list(spec.hist_balance[0].model_dump().keys())
    _write_csv(
        data_dir / "balance_sheet.csv",
        bs_fields,
        [r.model_dump() for r in spec.hist_balance],
    )

    # 3. cash_flow.csv
    cf_fields = list(spec.hist_cashflow[0].model_dump().keys())
    _write_csv(
        data_dir / "cash_flow.csv",
        cf_fields,
        [r.model_dump() for r in spec.hist_cashflow],
    )

    # 4. peer_comps.csv
    peer_fields = list(spec.capital.peers[0].model_dump().keys())
    _write_csv(
        data_dir / "peer_comps.csv",
        peer_fields,
        [p.model_dump() for p in spec.capital.peers],
    )

    # 5. revenue_drivers.json
    rev_payload: Dict[str, Any] = {
        "company_name": spec.company.company_name,
        "ticker_alias": spec.company.ticker_alias,
        "historical_years": spec.company.historical_years,
        "forecast_years": spec.company.forecast_years,
        "revenue_mode": spec.features.revenue_mode,
        "fx_curve": spec.operating.fx_curve.model_dump() if spec.operating.fx_curve else None,
        "segments": [s.model_dump() for s in spec.operating.segments] if spec.operating.segments else None,
        "drivers": spec.operating.drivers.model_dump() if spec.operating.drivers else None,
        "operating_assumptions": {
            "sga_pct_rev": spec.operating.sga_pct_rev,
            "rd_pct_rev": spec.operating.rd_pct_rev,
            "sbc_pct_rev": spec.operating.sbc_pct_rev,
            "sbc_mode": spec.features.sbc_mode,
            "capex_pct_rev": spec.operating.capex_pct_rev,
            "da_mode": spec.features.da_mode,
            "da_pct_rev": spec.operating.da_pct_rev,
            "existing_ppe_da_schedule": spec.operating.existing_ppe_da_schedule,
            "new_capex_useful_life_years": spec.operating.new_capex_useful_life_years,
            "capex_first_year_dep_factor": spec.features.capex_first_year_dep_factor,
            "dso_days": spec.operating.dso_days,
            "dio_days": spec.operating.dio_days,
            "prepaid_pct_rev": spec.operating.prepaid_pct_rev,
            "dpo_days": spec.operating.dpo_days,
            "deferred_rev_pct_rev": spec.operating.deferred_rev_pct_rev,
            "accrued_pct_opex": spec.operating.accrued_pct_opex,
            "tax_mode": spec.features.tax_mode,
            "tax_rates": spec.operating.tax_rates,
            "beginning_nol_balance": spec.operating.beginning_nol_balance,
            "nol_utilization_cap": spec.operating.nol_utilization_cap,
        },
    }
    (data_dir / "revenue_drivers.json").write_text(
        json.dumps(rev_payload, indent=2), encoding="utf-8"
    )

    # 6. capital_structure.json
    cap_payload = {
        "valuation_date": spec.company.valuation_date,
        "stub_fraction": spec.features.stub_fraction,
        "discounting_convention": spec.features.discounting_convention,
        "peer_beta_aggregation": spec.features.peer_beta_agg,
        "risk_free_rate": spec.capital.risk_free_rate,
        "equity_risk_premium": spec.capital.equity_risk_premium,
        "size_premium": spec.capital.size_premium,
        "country_risk_premium": spec.capital.country_risk_premium,
        "target_equity_weight": spec.capital.target_equity_weight,
        "target_debt_weight": spec.capital.target_debt_weight,
        "target_preferred_weight": spec.capital.target_preferred_weight,
        "preferred_cost_of_capital": spec.capital.preferred_cost_of_capital,
        "marginal_tax_rate": spec.capital.marginal_tax_rate,
        "debt_tranches": [d.model_dump() for d in spec.capital.debt_tranches],
        "basic_shares_m": spec.capital.basic_shares_m,
        "rsu_shares_m": spec.capital.rsu_shares_m,
        "option_tranches": [o.model_dump() for o in spec.capital.option_tranches],
        "terminal_value": {
            "tv_mode": spec.features.tv_mode,
            "tv_pgm_weight": spec.features.tv_pgm_weight,
            "terminal_growth_rate": spec.capital.terminal_growth_rate,
            "exit_multiple": spec.capital.exit_multiple,
        },
        "sensitivity": {
            "row_wacc_offsets": spec.capital.sens_wacc_offsets,
            "col_param": spec.features.sensitivity_col_param,
            "col_values": spec.capital.sens_col_values,
        },
    }
    (data_dir / "capital_structure.json").write_text(
        json.dumps(cap_payload, indent=2), encoding="utf-8"
    )

    # 7. analyst_notes.md
    notes_tpl = jinja_env.get_template("analyst_notes.md.j2")
    (data_dir / "analyst_notes.md").write_text(
        notes_tpl.render(spec=spec), encoding="utf-8"
    )


def compile_harbor_task(spec: TaskSpec, out_root: Path) -> Tuple[Path, GroundTruth]:
    """Compile a single TaskSpec into a complete Harbor task directory."""
    gt = solve_dcf(spec)
    task_dir = out_root / spec.task_id
    if task_dir.exists():
        shutil.rmtree(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)

    jinja_env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        trim_blocks=True,
        lstrip_blocks=True,
    )

    # 1. task.toml & instruction.md
    (task_dir / "task.toml").write_text(
        jinja_env.get_template("task.toml.j2").render(spec=spec), encoding="utf-8"
    )
    (task_dir / "instruction.md").write_text(
        jinja_env.get_template("instruction.md.j2").render(spec=spec), encoding="utf-8"
    )

    # 2. environment/Dockerfile & environment/data/*
    env_dir = task_dir / "environment"
    env_dir.mkdir(parents=True, exist_ok=True)
    (env_dir / "Dockerfile").write_text(
        jinja_env.get_template("Dockerfile.j2").render(spec=spec), encoding="utf-8"
    )
    _export_raw_data_room(spec, env_dir / "data", jinja_env)

    # 3. solution/reference.xlsx & solution/solve.sh
    sol_dir = task_dir / "solution"
    sol_dir.mkdir(parents=True, exist_ok=True)
    build_reference_workbook(spec, sol_dir / "reference.xlsx")
    solve_sh = sol_dir / "solve.sh"
    solve_sh.write_text(
        "#!/bin/bash\nset -euo pipefail\ncp /solution/reference.xlsx /app/output.xlsx\n",
        encoding="utf-8",
    )
    _make_executable(solve_sh)

    # 4. tests/test.sh, tests/verify_dcf.py, tests/ground_truth.json
    tests_dir = task_dir / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(VERIFIER_TEMPLATE_DIR / "verify_dcf.py", tests_dir / "verify_dcf.py")
    test_sh = tests_dir / "test.sh"
    shutil.copy2(VERIFIER_TEMPLATE_DIR / "test.sh", test_sh)
    _make_executable(test_sh)
    (tests_dir / "ground_truth.json").write_text(
        json.dumps(gt.model_dump(), indent=2), encoding="utf-8"
    )

    return task_dir, gt
