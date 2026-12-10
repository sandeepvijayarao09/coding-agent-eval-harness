#!/usr/bin/env bash
# Regenerate results/summary.md and the dashboard data from the committed runs.
#   bash scripts/report.sh [summary.md] [runs.json]
set -euo pipefail
cd "$(dirname "$0")/.."
MD=${1:-results/summary.md}
JSON=${2:-web/public/data/runs.json}
R=results/runs
uv run ceh report $R/haiku.json $R/haiku-sample2.json $R/haiku-repair1.json $R/sonnet.json $R/sonnet-repair1.json \
  --pair sonnet,haiku --pair haiku-sample2,haiku --pair haiku-repair1,haiku --pair sonnet-repair1,sonnet \
  --pair sonnet-repair1,haiku-repair1 --gate haiku-repair1,sonnet \
  --title "Coding-agent eval: Claude Haiku 5.5 vs Sonnet 5.5 on 107 sandboxed tasks" --md "$MD" --json "$JSON"
