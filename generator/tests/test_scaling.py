"""Zero-human-intervention scaling test: proves generator scales cleanly to N=20+ tasks."""

from __future__ import annotations

from generator.difficulty_sampler import generate_task_spec
from generator.task_compiler import compile_harbor_task


def test_procedural_scaling_20_unique_tasks(tmp_path):
    """Generate 20 tasks (12 curated + 8 procedural) deterministically with zero human input."""
    task_ids = set()
    for idx in range(20):
        spec = generate_task_spec(idx, base_seed=2026, allow_network=False)
        assert spec.task_id not in task_ids
        task_ids.add(spec.task_id)

        task_dir, gt = compile_harbor_task(spec, tmp_path)
        assert (task_dir / "task.toml").exists()
        assert (task_dir / "instruction.md").exists()
        assert (task_dir / "environment" / "Dockerfile").exists()
        assert (task_dir / "environment" / "data" / "income_statement.csv").exists()
        assert (task_dir / "solution" / "reference.xlsx").exists()
        assert (task_dir / "solution" / "solve.sh").exists()
        assert (task_dir / "tests" / "test.sh").exists()
        assert (task_dir / "tests" / "verify_dcf.py").exists()
        assert (task_dir / "tests" / "ground_truth.json").exists()
        # Ensure NO Excel template exists inside environment/data/
        assert not list((task_dir / "environment" / "data").glob("*.xlsx"))
        assert gt.implied_share_price > 15.0
