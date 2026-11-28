#!/usr/bin/env python3
"""Aggregate Harbor job results & verification_report.json into README tables and failure analysis.

Usage:
    python3 scripts/analyze_results.py --job-dir jobs/<job_name> --label "Claude Opus 4.6"
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any, Dict, List


def collect_job_reports(job_dir: Path) -> List[Dict[str, Any]]:
    """Find all trial verifier reports inside a Harbor job directory."""
    records: List[Dict[str, Any]] = []
    for report_path in sorted(job_dir.rglob("verification_report.json")):
        try:
            rep = json.loads(report_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        reward_path = report_path.parent / "reward.txt"
        reward_txt = float(reward_path.read_text(encoding="utf-8").strip()) if reward_path.exists() else rep.get("reward", 0.0)
        rep["reward_txt"] = reward_txt
        rep["trial_dir"] = str(report_path.parent.parent)
        records.append(rep)

    # Also capture any trials where verification_report.json was missing (e.g. timeout/crash)
    seen_ids = {r.get("task_id") for r in records}
    for reward_path in sorted(job_dir.rglob("reward.txt")):
        if (reward_path.parent / "verification_report.json").exists():
            continue
        trial_name = reward_path.parent.parent.name
        task_id = trial_name.split("__")[0]
        if task_id in seen_ids:
            continue
        try:
            rval = float(reward_path.read_text(encoding="utf-8").strip())
        except Exception:
            rval = 0.0
        records.append(
            {
                "task_id": task_id,
                "difficulty": "unknown",
                "reward": rval,
                "reward_txt": rval,
                "strict_pass": rval >= 1.0,
                "formula_ratio": 0.0,
                "excel_errors": [],
                "block_scores": {},
                "worst_mismatches": [],
                "recalc_error": "Missing verification_report.json",
            }
        )

    records.sort(key=lambda x: str(x.get("task_id", "")))
    return records


def format_markdown_summary(records: List[Dict[str, Any]], label: str) -> str:
    if not records:
        return f"No verification reports found for {label}."

    lines: List[str] = []
    lines.append(f"### Evaluation Results: {label}")
    lines.append("")
    lines.append(
        "| Task ID | Difficulty | Reward | Strict Pass | Formula % | Excel Errs | WACC | Proj | CashFlow | Valuation | Bridge | Sens |"
    )
    lines.append("| :--- | :---: | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")

    for r in records:
        bs = r.get("block_scores", {})
        lines.append(
            f"| `{r['task_id']}` | {r.get('difficulty', '-')} | "
            f"{r.get('reward_txt', 0.0):.4f} | {'PASS' if r.get('strict_pass') else 'FAIL'} | "
            f"{r.get('formula_ratio', 0.0)*100:.1f}% | {len(r.get('excel_errors', []))} | "
            f"{bs.get('wacc', 0.0)*100:.0f}% | {bs.get('projections', 0.0)*100:.0f}% | "
            f"{bs.get('cashflow', 0.0)*100:.0f}% | {bs.get('valuation', 0.0)*100:.0f}% | "
            f"{bs.get('bridge', 0.0)*100:.0f}% | {bs.get('sensitivity', 0.0)*100:.0f}% |"
        )

    mean_rew = statistics.mean(r.get("reward_txt", 0.0) for r in records)
    strict_cnt = sum(1 for r in records if r.get("strict_pass"))
    mean_fml = statistics.mean(r.get("formula_ratio", 0.0) for r in records)
    lines.append("")
    lines.append(
        f"**Overall ({len(records)} tasks):** Mean Reward = **{mean_rew:.4f}** | "
        f"Strict Pass Rate = **{strict_cnt}/{len(records)} ({strict_cnt/len(records)*100:.1f}%)** | "
        f"Mean Formula Coverage = **{mean_fml*100:.1f}%**"
    )

    # Tier breakdown
    tiers = ["medium_hard", "hard", "frontier"]
    lines.append("")
    lines.append("#### Breakdown by Difficulty Tier")
    lines.append("| Tier | Tasks | Mean Reward | Strict Pass |")
    lines.append("| :--- | ---: | ---: | ---: |")
    for t in tiers:
        sub = [r for r in records if r.get("difficulty") == t]
        if not sub:
            continue
        t_mean = statistics.mean(r.get("reward_txt", 0.0) for r in sub)
        t_pass = sum(1 for r in sub if r.get("strict_pass"))
        lines.append(f"| `{t}` | {len(sub)} | {t_mean:.4f} | {t_pass}/{len(sub)} |")

    # Failure diagnostics
    failed = [r for r in records if not r.get("strict_pass")]
    if failed:
        lines.append("")
        lines.append("#### Failure Case Diagnostics")
        for r in failed:
            lines.append(f"- **`{r['task_id']}`** (reward=`{r.get('reward_txt', 0.0):.4f}`):")
            if r.get("recalc_error"):
                lines.append(f"  - Recalc/Structure Error: `{r['recalc_error']}`")
            if r.get("excel_errors"):
                lines.append(f"  - Excel Errors ({len(r['excel_errors'])}): `{r['excel_errors'][:3]}`")
            if r.get("formula_failures"):
                lines.append(
                    f"  - Formula Audit Failures ({len(r['formula_failures'])}): "
                    f"`{r['formula_failures'][:3]}`"
                )
            if r.get("worst_mismatches"):
                top3 = r["worst_mismatches"][:3]
                lines.append(f"  - Worst Numerical Mismatches: `{top3}`")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze Harbor DCFEval job outputs.")
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--label", default="Model")
    parser.add_argument("--out-json", type=Path, default=None)
    args = parser.parse_args()

    records = collect_job_reports(args.job_dir)
    print(format_markdown_summary(records, args.label))
    if args.out_json:
        args.out_json.write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
