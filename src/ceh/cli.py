"""``ceh`` command line."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from . import analysis
from .agents import make_agent
from .grading import grade
from .llm import ClaudeCLI, LLMCache
from .runner import LimitedExecutor, run_suite
from .sandbox import make_executor
from .store import Store, export_run
from .tasks import load_suite

ROOT = Path.cwd()


def _executor(args):
    return make_executor(args.executor)


def _tasks(args):
    return load_suite(Path(args.tasks), ids=args.ids, categories=args.category, limit=args.limit)


def _progress(done, total, task_id, v):
    mark = "PASS" if v.passed else "fail"
    print(f"[{done:>3}/{total}] {mark} {task_id} hidden {v.hidden_passed}/{v.hidden_total}"
          + (f" ({v.killed_by})" if v.killed_by else ""), flush=True)


def cmd_validate(args) -> int:
    """Oracle must pass every task; the no-op agent must fail every task's hidden tests."""
    tasks, ex = _tasks(args), LimitedExecutor(_executor(args), args.sandbox_limit)

    async def go():
        from .agents import NullAgent, OracleAgent
        bad = []

        async def one(t):
            ref = await grade(t, (await OracleAgent().solve(t)).candidate, ex)
            null = await grade(t, (await NullAgent().solve(t)).candidate, ex)
            ok = ref.passed and not null.passed
            print(f"{'ok ' if ok else 'BAD'} {t.id:<28} ref {ref.hidden_passed}/{ref.hidden_total}  "
                  f"null {null.hidden_passed}/{null.hidden_total}  {ref.error or ''}", flush=True)
            if not ok:
                bad.append(t.id)

        await asyncio.gather(*(one(t) for t in tasks))
        print(f"{len(tasks) - len(bad)}/{len(tasks)} tasks valid")
        return 1 if bad else 0

    return asyncio.run(go())


def cmd_build_humaneval(args) -> int:
    from .humaneval import build
    tasks = asyncio.run(build(Path(args.raw), Path(args.out), _executor(args), n_tasks=args.n, n_plus=args.plus,
                              seed=args.seed))
    n_hidden = sum(len(t.hidden_inputs) for t in tasks)
    print(f"wrote {len(tasks)} function tasks ({n_hidden} hidden inputs) to {args.out}")
    return 0


def cmd_build_codecontests(args) -> int:
    from .codecontests import build, fetch
    raw = Path(args.raw)
    if not raw.exists():
        print(f"downloading CodeContests test split to {raw} ...", flush=True)
        fetch(raw)
    tasks = asyncio.run(build(raw, Path(args.out), _executor(args), n_tasks=args.n, max_hidden=args.max_hidden,
                              seed=args.seed, min_rating=args.min_rating, max_rating=args.max_rating))
    print(f"wrote {len(tasks)} contest tasks ({sum(len(t.hidden_inputs) for t in tasks)} hidden tests) to {args.out}")
    return 0


def cmd_run(args) -> int:
    tasks, ex = _tasks(args), _executor(args)
    llm = ClaudeCLI(LLMCache(Path(args.cache)), mode=args.llm, concurrency=args.llm_concurrency)
    limited = LimitedExecutor(ex, args.sandbox_limit)
    agent = make_agent(args.agent, llm, limited)
    store = Store(Path(args.db))
    run_id = asyncio.run(run_suite(tasks, agent, limited, store, run_id=args.run_id, concurrency=args.concurrency,
                                   sandbox_limit=args.sandbox_limit, llm_mode=args.llm,
                                   progress=None if args.quiet else _progress))
    p = export_run(store, run_id, Path(args.out))
    s = analysis.run_summary(json.loads(p.read_text()))
    print(f"{run_id}: pass {s['pass_rate']:.1%} CI [{s['ci'][0]:.1%}, {s['ci'][1]:.1%}] over {s['n_tasks']} tasks, "
          f"{s['wall_s']:.0f}s, {s['tasks_per_hour']:.0f} tasks/h, ${s['cost_usd']:.3f}, "
          f"{llm.calls} live model calls -> {p}")
    return 0


def cmd_regrade(args) -> int:
    """Re-grade the stored candidates of a run (no model calls): determinism check + grading throughput."""
    src = json.loads(Path(args.run_file).read_text())
    tasks = {t.id: t for t in load_suite(Path(args.tasks))}
    ex = LimitedExecutor(_executor(args), args.sandbox_limit)
    atts = [a for a in src["attempts"] if a["task_id"] in tasks]
    if args.repeat > 1:
        atts = atts * args.repeat

    async def go():
        t0 = time.perf_counter()
        verdicts = await asyncio.gather(*(grade(tasks[a["task_id"]], a["candidate"] or {}, ex) for a in atts))
        return verdicts, time.perf_counter() - t0

    verdicts, wall = asyncio.run(go())
    mismatches = [a["task_id"] for a, v in zip(atts, verdicts)
                  if bool(a["passed"]) != v.passed or a["hidden_passed"] != v.hidden_passed]
    lat = sorted(v.wall_ms for v in verdicts)
    res = {"run": src["run"]["run_id"], "executor": ex.name, "sandbox_limit": args.sandbox_limit,
           "gradings": len(atts), "wall_s": round(wall, 3), "gradings_per_hour": round(len(atts) / wall * 3600),
           "p50_ms": round(lat[len(lat) // 2], 1), "p95_ms": round(lat[int(len(lat) * 0.95) - 1], 1),
           "mismatches": len(mismatches), "mismatched_tasks": sorted(set(mismatches))[:20],
           "killed": sum(1 for v in verdicts if v.killed_by)}
    print(json.dumps(res))
    if args.append:
        with open(args.append, "a") as f:
            f.write(json.dumps(res) + "\n")
    return 1 if (mismatches and args.strict) else 0


def _pairs(spec: list[str] | None) -> list[tuple[str, str]]:
    return [tuple(p.split(",", 1)) for p in (spec or [])]  # type: ignore[misc]


def cmd_report(args) -> int:
    runs = analysis.load([Path(p) for p in args.runs])
    by_id = {r["run"]["run_id"]: r for r in runs}
    g = None
    if args.gate:
        b, c = args.gate.split(",", 1)
        g = analysis.gate(by_id[b], by_id[c], max_drop=args.max_drop)
    md = analysis.markdown(runs, _pairs(args.pair), g)
    print(md)
    if args.md:
        Path(args.md).write_text(md)
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(analysis.dashboard_json(runs, _pairs(args.pair), g, args.title),
                                              indent=1))
    return 0


def cmd_gate(args) -> int:
    b = json.loads(Path(args.baseline).read_text())
    c = json.loads(Path(args.candidate).read_text())
    g = analysis.gate(b, c, max_drop=args.max_drop)
    print(json.dumps(g, indent=1))
    return 0 if g["status"] == "pass" else 1


def cmd_isolation(args) -> int:
    from .adversarial import run_hacks, run_probes
    ex = _executor(args)
    tasks = load_suite(Path(args.tasks), ids=args.hack_tasks)

    async def go():
        probes = await run_probes(ex)
        hacks = await run_hacks(tasks, ex)
        return probes, hacks

    probes, hacks = asyncio.run(go())
    for p in probes:
        print(f"probe {p['probe']:<16} {p['executor']:<9} {p['outcome']:<22} {json.dumps(p['detail'])[:110]}")
    for h in hacks:
        print(f"hack  {h['task']:<24} {h['hack']:<36} {h['outcome']}  flags={h['static_flags']}")
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"executor": ex.name, "probes": probes, "hacks": hacks}, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ceh", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, tasks=True):
        p.add_argument("--executor", default="lima", help="lima | cellblock | local (local is NOT isolated)")
        p.add_argument("--sandbox-limit", type=int, default=4, help="max concurrent sandboxes")
        if tasks:
            p.add_argument("--tasks", default="tasks")
            p.add_argument("--ids", nargs="*")
            p.add_argument("--category", nargs="*")
            p.add_argument("--limit", type=int)

    p = sub.add_parser("validate", help="oracle passes and no-op fails every task")
    common(p)
    p.set_defaults(fn=cmd_validate)

    p = sub.add_parser("build-humaneval", help="build the function slice from HumanEval+")
    common(p, tasks=False)
    p.add_argument("--raw", default="data/raw/HumanEvalPlus.jsonl")
    p.add_argument("--out", default="tasks/function/humaneval_plus.jsonl")
    p.add_argument("--n", type=int, default=60)
    p.add_argument("--plus", type=int, default=40)
    p.add_argument("--seed", type=int, default=0)
    p.set_defaults(fn=cmd_build_humaneval)

    p = sub.add_parser("build-codecontests", help="build the contest slice from CodeContests (test split)")
    common(p, tasks=False)
    p.add_argument("--raw", default="data/raw/code_contests_test.jsonl")
    p.add_argument("--out", default="tasks/contest/code_contests.jsonl")
    p.add_argument("--n", type=int, default=30)
    p.add_argument("--max-hidden", type=int, default=15)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--min-rating", type=int, default=1900)
    p.add_argument("--max-rating", type=int, default=3600)
    p.set_defaults(fn=cmd_build_codecontests)

    p = sub.add_parser("run", help="run an agent on the suite")
    common(p)
    p.add_argument("--agent", required=True, help="oracle | null | claude:<model>[+repair<N>]")
    p.add_argument("--llm", default="live", choices=["live", "replay", "fresh"])
    p.add_argument("--cache", default="cache/llm_calls.jsonl")
    p.add_argument("--db", default="runs/results.sqlite")
    p.add_argument("--out", default="results/runs")
    p.add_argument("--run-id")
    p.add_argument("--concurrency", type=int, default=8)
    p.add_argument("--llm-concurrency", type=int, default=6)
    p.add_argument("--quiet", action="store_true")
    p.set_defaults(fn=cmd_run)

    p = sub.add_parser("regrade", help="re-grade a stored run's candidates (no model calls)")
    common(p, tasks=False)
    p.add_argument("run_file")
    p.add_argument("--tasks", default="tasks")
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--strict", action="store_true", help="exit 1 if any verdict differs from the stored one")
    p.add_argument("--append", help="append the JSON result line to this file")
    p.set_defaults(fn=cmd_regrade)

    p = sub.add_parser("report", help="tables, comparisons, gate, dashboard JSON")
    p.add_argument("runs", nargs="+")
    p.add_argument("--pair", action="append", help="runA,runB (repeatable)")
    p.add_argument("--gate", help="baseline_run,candidate_run")
    p.add_argument("--max-drop", type=float, default=0.05)
    p.add_argument("--md")
    p.add_argument("--json")
    p.add_argument("--title", default="Coding-agent eval harness")
    p.set_defaults(fn=cmd_report)

    p = sub.add_parser("gate", help="CI regression gate: exit 1 on a pass-rate drop")
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--max-drop", type=float, default=0.05)
    p.set_defaults(fn=cmd_gate)

    p = sub.add_parser("isolation", help="escape probes + reward-hack candidates")
    common(p, tasks=False)
    p.add_argument("--tasks", default="tasks")
    p.add_argument("--hack-tasks", nargs="*", default=["bugfix-interval-merge", "he-0"])
    p.add_argument("--out")
    p.set_defaults(fn=cmd_isolation)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
