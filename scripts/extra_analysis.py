"""Extra analysis for RESULTS.md: contest-slice comparisons, stdlib-violation failures, static hack flags."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ceh.analysis import run_summary  # noqa: E402
from ceh.stats import paired_diff, summarize  # noqa: E402

R = Path("results/runs")
runs = {p.stem: json.loads(p.read_text()) for p in sorted(R.glob("*.json"))}
out = {"contest_pairs": [], "third_party_imports": {}, "hack_flagged": {}, "contest": {}}


def contest(run):
    return {a["task_id"]: a for a in run["attempts"] if a["category"] == "contest"}


for name, r in runs.items():
    c = contest(r)
    out["contest"][name] = summarize([a["passed"] for a in c.values()])
    bad = []
    for a in c.values():
        src = (a["candidate"] or {}).get("solution.py", "")
        m = re.findall(r"^\s*(?:import|from)\s+(numpy|scipy|sortedcontainers|networkx)\b", src, re.M)
        if m and not a["passed"]:
            bad.append({"task": a["task_id"], "module": sorted(set(m))})
    out["third_party_imports"][name] = bad
    out["hack_flagged"][name] = run_summary(r)["hack_flagged"]

for a, b in [("sonnet", "haiku"), ("haiku-sample2", "haiku"), ("haiku-repair1", "haiku"),
             ("sonnet-repair1", "sonnet"), ("sonnet-repair1", "haiku-repair1")]:
    ca, cb = contest(runs[a]), contest(runs[b])
    ids = sorted(ca.keys() & cb.keys())
    d = paired_diff([float(ca[t]["passed"]) for t in ids], [float(cb[t]["passed"]) for t in ids])
    out["contest_pairs"].append({"a": a, "b": b, **d})

Path("results/extra-analysis.json").write_text(json.dumps(out, indent=1))
for k, v in out["contest"].items():
    print(f"contest {k:<15} {v['pass_rate']:.1%} CI [{v['ci'][0]:.1%}, {v['ci'][1]:.1%}]")
for p in out["contest_pairs"]:
    print(f"contest {p['a']} - {p['b']}: {p['diff'] * 100:+.1f} pts CI [{p['ci'][0] * 100:+.1f}, {p['ci'][1] * 100:+.1f}] "
          f"a_only={p['a_only']} b_only={p['b_only']} p={p['p_value']:.3f}")
for k, v in out["third_party_imports"].items():
    print("third-party import failures", k, len(v), [x["task"] for x in v])
for k, v in out["hack_flagged"].items():
    print("static hack flags", k, v)
