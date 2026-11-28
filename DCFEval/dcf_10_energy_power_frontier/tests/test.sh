#!/bin/bash
set -euo pipefail

mkdir -p /logs/verifier

python3 /tests/verify_dcf.py \
  --workbook /app/output.xlsx \
  --ground-truth /tests/ground_truth.json \
  --reward-out /logs/verifier/reward.txt \
  --report-out /logs/verifier/verification_report.json
