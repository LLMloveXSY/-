#!/bin/bash
# Reference commands to reproduce DCFEval generation, Oracle verification, and Frontier evaluation.
set -euo pipefail

# 1. Regenerate 12 DCFEval tasks deterministically (scales to any --count N)
python3 -m generator.cli build --out DCFEval --count 12 --seed 42 --manifest generator/cache/manifest_12.json

# 2. Verify Oracle passes 100% (all 12 tasks reward = 1.0)
harbor run -p DCFEval -a oracle --n-concurrent 4

# 3. Verify NOP baseline gets 0.0 across all 12 tasks
harbor run -p DCFEval -a nop --n-concurrent 4

# 4. Evaluate Frontier Model (example using claude-code / codex / terminus-2)
# harbor run -p DCFEval -a claude-code -m anthropic/claude-opus-4-6 --n-concurrent 3
# harbor run -p DCFEval -a codex -m openai/gpt-5.2 --n-concurrent 3
# harbor run -p DCFEval -a terminus-2 -m moonshot/kimi-k2.5 --n-concurrent 3
