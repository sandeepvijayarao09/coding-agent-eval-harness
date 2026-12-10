#!/usr/bin/env bash
# End-to-end demo with no model access: validate tasks, replay recorded Sonnet answers, grade them,
# compare against the committed run and gate it.
#   bash scripts/demo.sh            # uses the Lima VM's cellblock if available, else the local executor
#   EXECUTOR=local bash scripts/demo.sh
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -z "${EXECUTOR:-}" ]; then
  if command -v limactl >/dev/null && limactl list -q 2>/dev/null | grep -qx cellblock; then EXECUTOR=lima; else EXECUTOR=local; fi
fi
OUT=${TMPDIR:-/tmp}/ceh-demo
mkdir -p "$OUT"
echo "== executor: $EXECUTOR (local = NOT isolated)"
echo "== 1. validate 6 tasks: reference passes, no-op fails"
uv run ceh validate --executor "$EXECUTOR" --ids bugfix-interval-merge feature-json-pointer he-0 he-10 cc-1575_k cc-1579_g
echo "== 2. replay claude:sonnet from cache/llm_calls.jsonl on 12 tasks (no model calls)"
uv run ceh run --agent claude:sonnet --llm replay --executor "$EXECUTOR" --run-id demo-replay \
  --ids bugfix-interval-merge bugfix-text-wrap feature-json-pointer feature-toposort-cycle he-0 he-10 he-132 \
        cc-1575_k cc-1579_g cc-1586_f cc-1598_f cc-1600_e \
  --db "$OUT/demo.sqlite" --out "$OUT" --quiet
echo "== 3. the replayed verdicts must equal the committed sonnet run on those tasks"
uv run python scripts/compare_subset.py results/runs/sonnet.json "$OUT/demo-replay.json"
echo "== 4. gate the full committed sonnet run against haiku+repair1 (expected: FAIL, 6.5-point drop)"
uv run ceh gate --baseline results/runs/haiku-repair1.json --candidate results/runs/sonnet.json || echo "(gate exited 1 as expected)"
