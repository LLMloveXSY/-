#!/usr/bin/env python3
"""Uncheatable free-layout DCF Excel verifier for Harbor DCFEval tasks.

Verification pipeline:
  1. Structural check: verifies output.xlsx exists, is valid OOXML, and has `Summary`.
  2. Anti-spoof forced recalculation: strips cached formula results (<v>) via openpyxl
     re-save and recalculates all formulas from scratch via headless LibreOffice Calc.
  3. Global error & recursive formula graph audit:
     - Scans EVERY cell in EVERY sheet for Excel errors (#REF!, #DIV/0!, etc.).
     - Verifies every required KPI cell on Summary starts with '=' and recursively
       traces cross-sheet references to prove real formula computation (blocks hardcoded
       constants, literal wrappers like '=123.45', and links to hardcoded cells).
  4. Six-block numerical accuracy verification against ground_truth.json.
  5. Writes final score [0.0, 1.0] to reward.txt and rich diagnostics to
     verification_report.json for automated failure-case analysis.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import openpyxl

EXCEL_ERRORS = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!", "Err:")

BLOCK_WEIGHTS: Dict[str, float] = {
    "wacc": 0.15,
    "projections": 0.20,
    "cashflow": 0.20,
    "valuation": 0.20,
    "bridge": 0.15,
    "sensitivity": 0.10,
}

# Regex to extract Excel cell references (optionally sheet-qualified)
CELL_REF_RE = re.compile(
    r"(?:(?:'([^']+)'|([A-Za-z0-9_]+))!)?\$?([A-Za-z]{1,3})\$?([0-9]{1,7})"
)
EXCEL_FUNC_RE = re.compile(r"\b[A-Z][A-Z0-9_.]*\s*\(")
ARITH_OP_RE = re.compile(r"[+\-*/^]")


def _strip_and_recalculate(workbook_path: Path, tmp_dir: Path) -> Tuple[Optional[Path], Optional[str]]:
    """Strip cached values from formula cells and recalculate via headless LibreOffice."""
    stripped_path = tmp_dir / "stripped.xlsx"
    try:
        # Opening with data_only=False and saving via openpyxl drops cached values on formula cells!
        wb_raw = openpyxl.load_workbook(workbook_path, data_only=False)
        wb_raw.save(stripped_path)
    except Exception as exc:
        return None, f"Failed to load workbook with openpyxl: {exc}"

    libreoffice_bin = shutil.which("libreoffice") or shutil.which("soffice")
    if not libreoffice_bin:
        return None, "LibreOffice binary (libreoffice/soffice) not found in environment."

    recalc_dir = tmp_dir / "recalc"
    recalc_dir.mkdir(parents=True, exist_ok=True)
    # Use a fresh user profile dir so parallel Harbor containers/processes never collide
    profile_dir = tmp_dir / "lo_profile"
    cmd = [
        libreoffice_bin,
        f"-env:UserInstallation=file://{profile_dir}",
        "--headless",
        "--norestore",
        "--nolockcheck",
        "--convert-to",
        "xlsx",
        "--outdir",
        str(recalc_dir),
        str(stripped_path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except Exception as exc:
        return None, f"LibreOffice recalculation failed to run: {exc}"

    out_xlsx = recalc_dir / "stripped.xlsx"
    if proc.returncode != 0 or not out_xlsx.exists():
        return None, f"LibreOffice conversion failed (rc={proc.returncode}): {proc.stderr[:400]}"
    return out_xlsx, None


def _is_pure_reference(formula: str) -> Optional[Tuple[Optional[str], str]]:
    """If formula is just a direct cell link like '=Sheet2!B10' or '=B10', return (sheet, coord)."""
    body = formula[1:].strip()
    m = re.fullmatch(
        r"(?:(?:'([^']+)'|([A-Za-z0-9_]+))!)?\$?([A-Za-z]{1,3})\$?([0-9]{1,7})",
        body,
    )
    if not m:
        return None
    sheet = m.group(1) or m.group(2)
    coord = f"{m.group(3).upper()}{m.group(4)}"
    return sheet, coord


def _is_real_formula(
    wb_formulas: openpyxl.Workbook,
    sheet_name: str,
    coord: str,
    visited: Optional[Set[Tuple[str, str]]] = None,
    depth: int = 0,
) -> Tuple[bool, str]:
    """Recursively verify that a cell computes via a genuine Excel formula (not hardcoded)."""
    if visited is None:
        visited = set()
    if depth > 12:
        return False, "Formula reference chain exceeded max depth (possible cycle)"
    key = (sheet_name, coord)
    if key in visited:
        return False, "Circular formula link detected"
    visited.add(key)

    if sheet_name not in wb_formulas.sheetnames:
        return False, f"Referenced sheet '{sheet_name}' not found"
    raw_val = wb_formulas[sheet_name][coord].value
    if not isinstance(raw_val, str) or not raw_val.startswith("="):
        return False, f"Cell {sheet_name}!{coord} is hardcoded ({raw_val!r}), not a formula"

    # Case 1: Pure cross-sheet or same-sheet link -> follow upstream!
    pure = _is_pure_reference(raw_val)
    if pure is not None:
        target_sheet, target_coord = pure
        next_sheet = target_sheet or sheet_name
        return _is_real_formula(wb_formulas, next_sheet, target_coord, visited, depth + 1)

    # Case 2: Compound formula -> must reference at least one cell AND use a function or operator
    # (Special case: allow '=0' ONLY if expected value is 0.0, checked by caller!)
    body = raw_val[1:].strip()
    refs = CELL_REF_RE.findall(body)
    has_func = bool(EXCEL_FUNC_RE.search(body))
    has_op = bool(ARITH_OP_RE.search(body))
    if not refs:
        return False, f"Formula '{raw_val}' in {sheet_name}!{coord} has no cell references (literal wrapper)"
    if not (has_func or has_op):
        return False, f"Formula '{raw_val}' in {sheet_name}!{coord} lacks calculation operators/functions"
    return True, "ok"


def _scan_all_excel_errors(wb_values: openpyxl.Workbook) -> List[Dict[str, str]]:
    """Scan every cell across every sheet for Excel formula evaluation error strings."""
    errors: List[Dict[str, str]] = []
    for name in wb_values.sheetnames:
        ws = wb_values[name]
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if isinstance(v, str):
                    for err_tok in EXCEL_ERRORS:
                        if err_tok in v:
                            errors.append(
                                {"sheet": name, "cell": cell.coordinate, "error": v}
                            )
                            break
    return errors


def _value_matches(actual: Any, expected: float, is_rate: bool) -> Tuple[bool, Optional[float], Optional[float]]:
    """Compare recalculated numeric value against ground truth with domain tolerances."""
    if actual is None or isinstance(actual, bool):
        return False, None, None
    try:
        num = float(actual)
    except (TypeError, ValueError):
        return False, None, None
    if not math.isfinite(num):
        return False, num, None

    abs_err = abs(num - expected)
    if is_rate:
        # Rates / betas: pass within 10 bps (0.001) or 0.5% relative
        tol = max(0.001, 0.005 * abs(expected))
    else:
        # Dollar amounts / share counts / share price: pass within 0.5% relative or $0.05 floor
        tol = max(0.05, 0.005 * abs(expected))
    rel_err = abs_err / abs(expected) if abs(expected) > 1e-9 else abs_err
    return abs_err <= tol, num, rel_err


def verify_workbook(workbook_path: Path, ground_truth_path: Path) -> Dict[str, Any]:
    """Run full verification and return structured report including final reward."""
    gt = json.loads(ground_truth_path.read_text(encoding="utf-8"))
    summary_sheet = gt.get("summary_sheet", "Summary")
    cell_map: Dict[str, Dict[str, Any]] = gt["cell_map"]

    report: Dict[str, Any] = {
        "task_id": gt.get("task_id"),
        "difficulty": gt.get("difficulty"),
        "workbook_exists": workbook_path.exists(),
        "recalc_error": None,
        "excel_errors": [],
        "formula_required_count": 0,
        "formula_passed_count": 0,
        "formula_ratio": 0.0,
        "formula_failures": [],
        "block_scores": {},
        "raw_numerical_score": 0.0,
        "reward": 0.0,
        "strict_pass": False,
        "cell_results": {},
        "worst_mismatches": [],
    }

    if not workbook_path.exists():
        report["recalc_error"] = f"Output workbook not found at {workbook_path}"
        return report

    with tempfile.TemporaryDirectory(prefix="dcfeval_verify_") as tmp:
        recalc_path, recalc_err = _strip_and_recalculate(workbook_path, Path(tmp))
        if recalc_err or recalc_path is None:
            report["recalc_error"] = recalc_err
            return report

        wb_formulas = openpyxl.load_workbook(workbook_path, data_only=False)
        wb_values = openpyxl.load_workbook(recalc_path, data_only=True)

        if summary_sheet not in wb_formulas.sheetnames:
            report["recalc_error"] = (
                f"Required summary sheet '{summary_sheet}' missing. Found: {wb_formulas.sheetnames}"
            )
            return report

        # 1. Global Excel error scan
        excel_errors = _scan_all_excel_errors(wb_values)
        report["excel_errors"] = excel_errors

        ws_val = wb_values[summary_sheet]
        block_hits: Dict[str, int] = {b: 0 for b in BLOCK_WEIGHTS}
        block_totals: Dict[str, int] = {b: 0 for b in BLOCK_WEIGHTS}
        mismatches: List[Dict[str, Any]] = []

        # 2. Per-cell formula audit + numerical check
        for coord, meta in cell_map.items():
            key = meta["key"]
            block = meta["block"]
            expected = float(meta["value"])
            is_rate = bool(meta.get("is_rate", False))
            req_formula = bool(meta.get("require_formula", True))

            block_totals[block] = block_totals.get(block, 0) + 1

            # Formula check (for metrics whose true ground-truth value is identically 0.0,
            # such as NOL utilized on a non-NOL task, allow literal 0, =0, or a link to 0)
            formula_ok = True
            formula_reason = "not_required"
            if req_formula:
                if abs(expected) < 1e-9:
                    formula_ok = True
                    formula_reason = "zero_metric_ok"
                else:
                    report["formula_required_count"] += 1
                    formula_ok, formula_reason = _is_real_formula(wb_formulas, summary_sheet, coord)
                    if formula_ok:
                        report["formula_passed_count"] += 1
                    else:
                        report["formula_failures"].append(
                            {"cell": coord, "key": key, "reason": formula_reason}
                        )

            actual_raw = ws_val[coord].value
            num_ok, actual_num, rel_err = _value_matches(actual_raw, expected, is_rate)
            if num_ok:
                block_hits[block] = block_hits.get(block, 0) + 1
            else:
                mismatches.append(
                    {
                        "cell": coord,
                        "key": key,
                        "block": block,
                        "expected": round(expected, 6),
                        "actual": round(actual_num, 6) if actual_num is not None else actual_raw,
                        "rel_err": round(rel_err, 6) if rel_err is not None else None,
                    }
                )

            report["cell_results"][coord] = {
                "key": key,
                "block": block,
                "expected": round(expected, 6),
                "actual": round(actual_num, 6) if actual_num is not None else actual_raw,
                "num_ok": num_ok,
                "formula_ok": formula_ok,
            }

        # 3. Aggregate block scores & apply formula/error gates
        raw_score = 0.0
        for b, weight in BLOCK_WEIGHTS.items():
            tot = block_totals.get(b, 0)
            acc = (block_hits.get(b, 0) / tot) if tot > 0 else 1.0
            report["block_scores"][b] = round(acc, 6)
            raw_score += weight * acc

        req_cnt = report["formula_required_count"]
        formula_ratio = (report["formula_passed_count"] / req_cnt) if req_cnt > 0 else 1.0
        report["formula_ratio"] = round(formula_ratio, 6)
        report["raw_numerical_score"] = round(raw_score, 6)

        reward = raw_score * formula_ratio
        if excel_errors:
            reward = min(0.50, reward * 0.50)

        # Clean exact 1.0 when 100% pass, otherwise round to 6 decimals
        strict_pass = (
            len(mismatches) == 0
            and len(report["formula_failures"]) == 0
            and len(excel_errors) == 0
        )
        final_reward = 1.0 if strict_pass else round(max(0.0, min(0.999999, reward)), 6)

        mismatches.sort(key=lambda m: (m["rel_err"] is None, -(m["rel_err"] or 0.0)))
        report["worst_mismatches"] = mismatches[:15]
        report["strict_pass"] = strict_pass
        report["reward"] = final_reward
        return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify a DCFEval output.xlsx workbook.")
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--reward-out", type=Path, required=True)
    parser.add_argument("--report-out", type=Path, required=True)
    args = parser.parse_args()

    report = verify_workbook(args.workbook, args.ground_truth)
    args.reward_out.parent.mkdir(parents=True, exist_ok=True)
    args.report_out.parent.mkdir(parents=True, exist_ok=True)

    args.reward_out.write_text(f"{report['reward']}\n", encoding="utf-8")
    args.report_out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(
        f"[DCFEval Verifier] task={report['task_id']} reward={report['reward']} "
        f"strict_pass={report['strict_pass']} raw_num={report['raw_numerical_score']} "
        f"formula_ratio={report['formula_ratio']} excel_errors={len(report['excel_errors'])}"
    )


if __name__ == "__main__":
    main()
