"""Anti-cheat formula graph audit and Harbor schema compliance unit tests."""

from __future__ import annotations

import openpyxl

from generator.dcf_engine import solve_dcf
from generator.difficulty_sampler import generate_task_spec
from generator.excel_builder import build_reference_workbook
from generator.verifier_template.verify_dcf import _is_real_formula, _scan_all_excel_errors


def test_reference_workbook_passes_formula_graph_audit(tmp_path):
    """Every required cell in reference.xlsx must trace to a genuine Excel formula."""
    for idx in (0, 6, 10, 11):  # Medium-Hard, NOL Hard, ITM Conv Frontier, Full Stress Frontier
        spec = generate_task_spec(idx, base_seed=42, allow_network=False)
        gt = solve_dcf(spec)
        xlsx = tmp_path / f"{spec.task_id}.xlsx"
        build_reference_workbook(spec, xlsx)

        wb = openpyxl.load_workbook(xlsx, data_only=False)
        assert "Summary" in wb.sheetnames

        for coord, meta in gt.cell_map.items():
            if not meta.get("require_formula", True):
                continue
            if abs(float(meta["value"])) < 1e-9:
                continue
            ok, reason = _is_real_formula(wb, "Summary", coord)
            assert ok, f"{spec.task_id} {coord} ({meta['key']}) failed formula audit: {reason}"


def test_anticheat_blocks_hardcoded_and_literal_wrapper_and_links_to_hardcoded(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws2 = wb.create_sheet("Calc")

    # 1. Hardcoded float -> MUST FAIL
    ws["C10"] = 0.085
    ok, _ = _is_real_formula(wb, "Summary", "C10")
    assert not ok

    # 2. Literal formula wrapper '=123.45' -> MUST FAIL
    ws["C11"] = "=123.45"
    ok, _ = _is_real_formula(wb, "Summary", "C11")
    assert not ok

    # 3. Cross-sheet link to hardcoded cell -> MUST FAIL recursively
    ws2["B5"] = 42.0
    ws["C12"] = "=Calc!B5"
    ok, _ = _is_real_formula(wb, "Summary", "C12")
    assert not ok

    # 4. Cross-sheet link to real formula -> MUST PASS
    ws2["B6"] = 10.0
    ws2["B7"] = "=B5+B6"
    ws["C13"] = "=Calc!B7"
    ok, reason = _is_real_formula(wb, "Summary", "C13")
    assert ok, reason

    # 5. Excel error scanner detects #REF! and #DIV/0! anywhere in workbook
    ws2["D1"] = "#REF!"
    ws["E1"] = "#DIV/0!"
    errs = _scan_all_excel_errors(wb)
    assert len(errs) == 2
