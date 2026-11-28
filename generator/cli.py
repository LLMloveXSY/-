"""CLI entry point for DCFEval scalable benchmark generation.

Usage:
    python -m generator.cli build --out DCFEval --count 12 --seed 42
    python -m generator.cli build --out DCFEval --count 50 --seed 2026 --offline
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List

from generator.difficulty_sampler import generate_task_spec
from generator.task_compiler import compile_harbor_task


def cmd_build(args: argparse.Namespace) -> None:
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_rows: List[dict] = []
    print(f"Building {args.count} DCFEval Harbor tasks in {out_dir} (seed={args.seed}, online_sec={not args.offline})...")

    for idx in range(args.count):
        spec = generate_task_spec(
            task_index=idx,
            base_seed=args.seed,
            allow_network=(not args.offline),
        )
        task_dir, gt = compile_harbor_task(spec, out_dir)
        row = {
            "task_id": spec.task_id,
            "difficulty": spec.difficulty,
            "sector": spec.company.sector,
            "company_name": spec.company.company_name,
            "valuation_date": spec.company.valuation_date,
            "source_provenance": spec.company.source_provenance,
            "revenue_mode": spec.features.revenue_mode,
            "da_mode": spec.features.da_mode,
            "sbc_mode": spec.features.sbc_mode,
            "tax_mode": spec.features.tax_mode,
            "discounting": f"{spec.features.discounting_convention} (f={spec.features.stub_fraction})",
            "tv_mode": f"{spec.features.tv_mode} ({int(spec.features.tv_pgm_weight*100)}% PGM)",
            "convertible_converted": gt.convertible_converted,
            "wacc": round(gt.wacc, 6),
            "enterprise_value": round(gt.enterprise_value, 2),
            "equity_value": round(gt.equity_value, 2),
            "diluted_shares_m": round(gt.diluted_shares_m, 2),
            "implied_share_price": round(gt.implied_share_price, 2),
            "task_path": str(task_dir),
        }
        summary_rows.append(row)
        print(
            f"  [{idx+1:02d}/{args.count:02d}] {spec.task_id:34s} | {spec.difficulty:11s} | "
            f"src={spec.company.source_provenance:28s} | WACC={gt.wacc:.2%} | Price=${gt.implied_share_price:6.2f}"
        )

    if args.manifest:
        manifest_path = Path(args.manifest).resolve()
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(summary_rows, indent=2), encoding="utf-8")
        print(f"Saved dataset manifest to {manifest_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="DCFEval scalable Harbor benchmark generator")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Generate N Harbor DCF benchmark tasks")
    p_build.add_argument("--out", default="DCFEval", help="Output dataset directory (default: DCFEval)")
    p_build.add_argument("--count", type=int, default=12, help="Number of tasks to generate (default: 12)")
    p_build.add_argument("--seed", type=int, default=42, help="Master deterministic seed (default: 42)")
    p_build.add_argument("--offline", action="store_true", help="Disable SEC EDGAR network fetch (use cache/parametric)")
    p_build.add_argument("--manifest", default="", help="Optional JSON manifest output path")
    p_build.set_defaults(func=cmd_build)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
