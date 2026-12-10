"""How big a regression does the CI gate catch? Degrade a real baseline run by flipping k of its passed tasks
to failures (deterministically spread over categories by seed), and find the smallest k that fails the gate.

    uv run python scripts/gate_sensitivity.py results/runs/sonnet.json
"""

import copy
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ceh.analysis import gate  # noqa: E402


def main(path: str, seeds: int = 20, max_drop: float = 0.05) -> None:
    base = json.loads(Path(path).read_text())
    passed = [a["task_id"] for a in base["attempts"] if a["passed"]]
    n = len(base["attempts"])
    rows = []
    for k in range(0, 9):
        fails = 0
        for s in range(seeds):
            lost = set(random.Random(s).sample(passed, k))
            cand = copy.deepcopy(base)
            cand["run"]["run_id"] = f"degraded-{k}"
            for a in cand["attempts"]:
                if a["task_id"] in lost:
                    a["passed"] = False
            fails += gate(base, cand, max_drop=max_drop)["status"] == "fail"
        rows.append({"lost_tasks": k, "drop_pts": round(100 * k / n, 2), "gate_fail_rate": fails / seeds})
        print(f"lose {k} of {n} tasks ({100 * k / n:.1f} pts): gate fails in {fails}/{seeds} draws")
    out = Path("results/gate-sensitivity.json")
    out.write_text(json.dumps({"baseline": base["run"]["run_id"], "n_tasks": n, "max_drop": max_drop,
                               "rows": rows}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/runs/sonnet.json")
