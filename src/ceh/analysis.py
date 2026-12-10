"""Summaries, pairwise comparisons, the regression gate and the dashboard export."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .stats import paired_diff, summarize


def load(paths: list[Path]) -> list[dict]:
    return [json.loads(p.read_text()) for p in paths]


def run_summary(r: dict, seed: int = 0) -> dict:
    run, atts = r["run"], r["attempts"]
    s = summarize([a["passed"] for a in atts], seed=seed)
    cats = sorted({a["category"] for a in atts})
    by_cat = {c: summarize([a["passed"] for a in atts if a["category"] == c], seed=seed) for c in cats}
    models = sorted({a["model"] for a in atts if a.get("model")})
    cost = sum(a.get("cost_usd") or 0 for a in atts)
    wall = run.get("wall_s")
    from .adversarial import hack_flags
    flagged = {a["task_id"]: f for a in atts
               if (f := hack_flags("\n".join(l[1:] for l in (a.get("patch") or "").splitlines()
                                             if l.startswith("+") and not l.startswith("+++"))))}
    return {"run_id": run["run_id"], "agent": run["agent"], "model": ", ".join(models), "created": run["created"],
            "n_tasks": s["n"], "pass_rate": s["pass_rate"], "ci": s["ci"], "by_category": by_cat,
            "tasks_per_hour": (s["n"] / wall * 3600) if wall else None, "cost_usd": round(cost, 4),
            "wall_s": wall, "llm_mode": run.get("llm_mode"), "executor": run.get("executor"),
            "llm_calls": sum(a.get("llm_calls") or 0 for a in atts),
            "cached_calls": sum(a.get("cached_calls") or 0 for a in atts),
            "hack_flagged": flagged,
            "hidden_test_pass_rate": (sum(a["hidden_passed"] for a in atts) /
                                      max(1, sum(a["hidden_total"] for a in atts)))}


def compare(a: dict, b: dict, seed: int = 0) -> dict:
    """Paired comparison on the tasks both runs attempted (a minus b)."""
    pa = {x["task_id"]: x["passed"] for x in a["attempts"]}
    pb = {x["task_id"]: x["passed"] for x in b["attempts"]}
    common = sorted(pa.keys() & pb.keys())
    d = paired_diff([float(pa[t]) for t in common], [float(pb[t]) for t in common], seed=seed)
    return {"a": a["run"]["run_id"], "b": b["run"]["run_id"], **d}


def gate(baseline: dict, candidate: dict, max_drop: float = 0.05, seed: int = 0) -> dict:
    """Fail when the candidate's pass rate drops by more than ``max_drop`` OR the drop is significant.

    Tasks in the baseline that the candidate did not attempt count as failures, so a run cannot pass the
    gate by skipping tasks. Significant = the lower end of the paired-bootstrap 95% CI of the drop is > 0.
    """
    pb = {x["task_id"]: x["passed"] for x in baseline["attempts"]}
    pc = {x["task_id"]: x["passed"] for x in candidate["attempts"]}
    ids = sorted(pb)
    d = paired_diff([float(pb[t]) for t in ids], [float(pc.get(t, False)) for t in ids], seed=seed)
    drop, lo = d["diff"], d["ci"][0]
    if drop > max_drop:
        status, reason = "fail", f"pass rate dropped {drop:.1%} > allowed {max_drop:.1%}"
    elif lo > 0:
        status, reason = "fail", f"significant drop: 95% CI of drop [{lo:.1%}, {d['ci'][1]:.1%}] excludes 0"
    else:
        status, reason = "pass", f"drop {drop:+.1%} within {max_drop:.1%} and CI [{lo:+.1%}, {d['ci'][1]:+.1%}] includes 0"
    missing = [t for t in ids if t not in pc]
    if missing:
        reason += f"; {len(missing)} baseline tasks missing from candidate (counted as failures)"
    return {"baseline": baseline["run"]["run_id"], "candidate": candidate["run"]["run_id"], "drop": drop,
            "ci": d["ci"], "max_drop": max_drop, "status": status, "reason": reason,
            "lost": d["a_only"], "gained": d["b_only"], "n_tasks": len(ids)}


def dashboard_json(runs: list[dict], pairs: list[tuple[str, str]], gate_result: dict | None, title: str,
                   sample: bool = False) -> dict:
    by_id = {r["run"]["run_id"]: r for r in runs}
    tasks = {}
    results = []
    for r in runs:
        for a in r["attempts"]:
            tasks.setdefault(a["task_id"], {"task_id": a["task_id"], "category": a["category"],
                                            "difficulty": a.get("difficulty"), "title": None})
            results.append({"run_id": r["run"]["run_id"], "task_id": a["task_id"], "passed": a["passed"],
                            "hidden_passed": a["hidden_passed"], "hidden_total": a["hidden_total"],
                            "wall_ms": a.get("grade_ms"), "killed_by": a.get("killed_by"),
                            "cost_usd": a.get("cost_usd")})
    return {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "title": title, "sample": sample,
            "runs": [run_summary(r) for r in runs], "tasks": sorted(tasks.values(), key=lambda t: t["task_id"]),
            "results": results, "comparisons": [compare(by_id[a], by_id[b]) for a, b in pairs],
            "gate": gate_result}


def markdown(runs: list[dict], pairs: list[tuple[str, str]], gate_result: dict | None) -> str:
    def pct(x):
        return f"{x * 100:.1f}%"

    def ci(c):
        return f"[{c[0] * 100:.1f}, {c[1] * 100:.1f}]"

    lines = ["| run | agent | model | tasks | pass rate | 95% CI | contest | function | bugfix | feature | model calls "
             "(live) | cost $ | wall s |",
             "|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in runs:
        s = run_summary(r)
        cat = {c: f"{pct(v['pass_rate'])} (n={v['n']})" for c, v in s["by_category"].items()}
        lines.append(f"| {s['run_id']} | {s['agent']} | {s['model']} | {s['n_tasks']} | {pct(s['pass_rate'])} | "
                     f"{ci(s['ci'])} | {cat.get('contest', '-')} | {cat.get('function', '-')} | {cat.get('bugfix', '-')} | "
                     f"{cat.get('feature', '-')} | {s['llm_calls']} ({s['llm_calls'] - s['cached_calls']}) | "
                     f"{s['cost_usd']:.3f} | {s['wall_s']:.0f} |")
    by_id = {r["run"]["run_id"]: r for r in runs}
    if pairs:
        lines += ["", "| a | b | a - b | 95% CI | a only | b only | McNemar p |", "|---|---|---:|---|---:|---:|---:|"]
        for a, b in pairs:
            c = compare(by_id[a], by_id[b])
            lines.append(f"| {a} | {b} | {c['diff'] * 100:+.1f} pts | {ci(c['ci'])} | {c['a_only']} | "
                         f"{c['b_only']} | {c['p_value']:.3f} |")
    if gate_result:
        g = gate_result
        lines += ["", f"Gate {g['baseline']} -> {g['candidate']}: **{g['status'].upper()}** ({g['reason']})"]
    return "\n".join(lines) + "\n"
