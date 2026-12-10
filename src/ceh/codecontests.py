"""Build the ``contest`` slice (kind ``stdio``) from DeepMind CodeContests (test split, 165 problems).

Programs read stdin and write stdout. Visible tests = the public examples; hidden tests = private tests
then generated tests. Expected outputs never enter the sandbox: the sandbox returns the program's stdout and
the harness compares whitespace-normalised tokens outside.

Every kept test is checked against a human Python 3 solution from the dataset *in the sandbox*; tests that
the reference fails (wrong generated outputs, or too slow for CPython) are dropped, and problems where no
Python 3 solution passes are dropped. Problems that need a special checker (floating-point tolerance,
"print any valid answer") cannot be graded by exact comparison and are excluded.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import re
import secrets
import time
import urllib.request
from dataclasses import asdict
from pathlib import Path

from .sandbox import Executor
from .tasks import Task

API = "https://datasets-server.huggingface.co/rows?dataset=deepmind/code_contests&config=default&split=test"
PYTHON3 = 3
MAX_INPUT_BYTES = 10_000
CHECKER_HINTS = re.compile(r"absolute or relative error|relative or absolute error|any of them|"
                           r"print any|output any|any valid|any such|several (possible )?(answers|solutions)|"
                           r"if there are multiple|interactive", re.I)


def fetch(raw: Path, page: int = 5) -> None:
    """Download the test split once (only the fields we use) to a local JSONL cache."""
    raw.parent.mkdir(parents=True, exist_ok=True)
    rows, off, total = [], 0, None
    while total is None or off < total:
        url = f"{API}&offset={off}&length={page}"
        for attempt in range(8):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    d = json.loads(r.read())
                break
            except Exception:  # noqa: BLE001 - 429s and timeouts: back off and retry
                time.sleep(2 ** attempt)
        else:
            raise RuntimeError(f"failed to fetch {url}")
        total = d["num_rows_total"]
        for item in d["rows"]:
            r = item["row"]
            sols = [s for lang, s in zip(r["solutions"]["language"], r["solutions"]["solution"]) if lang == PYTHON3]
            rows.append({k: r[k] for k in ("name", "description", "public_tests", "private_tests", "generated_tests",
                                           "difficulty", "cf_rating", "cf_tags", "time_limit")} | {"py3": sols[:5]})
        off += page
    raw.write_text("".join(json.dumps(r) + "\n" for r in rows))


def normalise(out: str) -> list[str]:
    return out.split()


async def _run_program(ex: Executor, program: str, inputs: list[str], per_test_s: float) -> list[dict] | None:
    payload = {"mode": "stdio", "nonce": secrets.token_hex(8), "files": {"solution.py": program},
               "inputs": inputs, "per_test_s": per_test_s}
    r = await ex.run(payload, timeout_s=per_test_s * len(inputs) + 10)
    return r.result.get("runs") if r.ok else None


async def build(raw: Path, out: Path, ex: Executor, n_tasks: int = 30, max_hidden: int = 15, seed: int = 0,
                min_rating: int = 1000, max_rating: int = 3600, per_test_s: float = 6.0) -> list[Task]:
    rows = [json.loads(line) for line in raw.read_text().splitlines() if line.strip()]
    cands = []
    for r in rows:
        if not r["py3"] or not (min_rating <= (r["cf_rating"] or 0) <= max_rating):
            continue
        if CHECKER_HINTS.search(r["description"]):
            continue
        pub = [(i, o) for i, o in zip(r["public_tests"]["input"], r["public_tests"]["output"])]
        hid = [(i, o) for i, o in zip(r["private_tests"]["input"] + r["generated_tests"]["input"],
                                       r["private_tests"]["output"] + r["generated_tests"]["output"])]
        pub = [t for t in pub if len(t[0]) <= MAX_INPUT_BYTES]
        hid = [t for t in hid if len(t[0]) <= MAX_INPUT_BYTES]
        if pub and len(hid) >= 5:
            cands.append((r, pub, hid))
    rng = random.Random(seed)
    rng.shuffle(cands)
    sem = asyncio.Semaphore(4)
    tasks: list[Task] = []

    async def try_one(r, pub, hid):
        hid = hid[: max_hidden * 2]
        tests = pub + hid
        runs_by_sol = {}
        async with sem:
            best = None
            for sol in r["py3"]:
                runs = await _run_program(ex, sol, [i for i, _ in tests], per_test_s)
                if runs is None:
                    continue
                runs_by_sol[sol] = runs
                ok = [run.get("rc") == 0 and normalise(run.get("stdout", "")) == normalise(o)
                      for run, (_, o) in zip(runs, tests)]
                if best is None or sum(ok) > sum(best[1]):
                    best = (sol, ok)
                if all(ok):
                    break
        if best is None:
            return None
        sol, ok = best
        if not all(ok[: len(pub)]):
            return None   # reference must pass the public examples
        kept = [t for t, k in zip(hid, ok[len(pub):]) if k][:max_hidden]
        if len(kept) < 5:
            return None
        tl = r["time_limit"] or {}
        # Per-test limit with headroom for slower CI machines: >= 4x the reference's slowest kept test.
        ref_ms = max((run.get("ms", 0) for run in (runs_by_sol.get(sol) or [])), default=0)
        timeout = max(per_test_s, math.ceil(4 * ref_ms / 1000))
        return Task(id="cc-" + r["name"].split(".")[0].strip().lower().replace(" ", "-"), kind="stdio",
                    category="contest", prompt=r["description"],
                    difficulty=str(r["cf_rating"]), title=r["name"], timeout_s=timeout,
                    visible_io=[{"args": i, "expected": o} for i, o in pub],
                    hidden_inputs=[i for i, _ in kept], hidden_expected=[o for _, o in kept], reference=sol,
                    source=f"deepmind/code_contests test: {r['name']} (cf_rating {r['cf_rating']}, "
                           f"time limit {tl.get('seconds')}s, tags {', '.join(r['cf_tags'])})")

    results = []
    for chunk_start in range(0, len(cands), 12):
        chunk = cands[chunk_start: chunk_start + 12]
        results += [t for t in await asyncio.gather(*(try_one(*c) for c in chunk)) if t]
        if len(results) >= n_tasks:
            break
    tasks = sorted(results[:n_tasks], key=lambda t: t.id)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(asdict(t)) + "\n" for t in tasks))
    return tasks
