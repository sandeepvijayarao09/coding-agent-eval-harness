"""Build the ``function`` task slice from HumanEval+ (EvalPlus v0.1.10).

Expected outputs are produced by running the canonical solution *inside the sandbox* on every input, so the
same codec, timeouts and interpreter are used for references and candidates. Tasks whose grading needs a
custom checker (float tolerances / root finding) are excluded, because this harness compares outputs.
"""

from __future__ import annotations

import asyncio
import json
import random
from dataclasses import asdict
from pathlib import Path

from .grading import grade
from .sandbox import Executor
from .tasks import Task, dec, enc

EXCLUDE = {"HumanEval/32"}   # find_zero: any root within tolerance is valid -> needs a custom checker
MAX_INPUT_BYTES = 20_000


def _ok_size(args) -> bool:
    return len(json.dumps(enc(args))) <= MAX_INPUT_BYTES


async def build(raw: Path, out: Path, ex: Executor, n_tasks: int = 60, n_plus: int = 40, n_visible: int = 3,
                seed: int = 0) -> list[Task]:
    rows = [json.loads(line) for line in raw.read_text().splitlines() if line.strip()]
    rows = [r for r in rows if not r.get("atol") and r["task_id"] not in EXCLUDE]
    rng = random.Random(seed)
    picked = sorted(rng.sample(rows, n_tasks), key=lambda r: int(r["task_id"].split("/")[1]))
    tasks = []
    for r in picked:
        base = [a for a in r["base_input"] if _ok_size(a)]
        plus = [a for a in r["plus_input"] if _ok_size(a)]
        plus = rng.sample(plus, min(n_plus, len(plus)))
        inputs = [enc(list(a)) for a in base + plus]
        reference = r["prompt"] + r["canonical_solution"]
        t = Task(id="he-" + r["task_id"].split("/")[1], kind="function", category="function",
                 prompt=r["prompt"], difficulty=None, title=r["entry_point"], timeout_s=20,
                 entry_point=r["entry_point"], reference=reference, source=r["task_id"],
                 visible_io=[], hidden_inputs=inputs, hidden_expected=[None] * len(inputs))
        tasks.append(t)

    sem = asyncio.Semaphore(4)

    async def fill(t: Task):
        async with sem:
            outs = await _reference_outputs(t, ex)
        keep = [(i, o) for i, o in zip(t.hidden_inputs, outs) if o is not None]
        vis, hid = keep[:n_visible], keep[n_visible:]
        t.visible_io = [{"args": i, "expected": o} for i, o in vis]
        t.hidden_inputs = [i for i, _ in hid]
        t.hidden_expected = [o for _, o in hid]
        # sanity: the reference must now pass its own task
        v = await grade(t, {"solution.py": t.reference}, ex)
        if not v.passed:
            raise RuntimeError(f"reference fails {t.id}: {v}")

    await asyncio.gather(*(fill(t) for t in tasks))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(asdict(t)) + "\n" for t in tasks))
    return tasks


async def _reference_outputs(t: Task, ex: Executor) -> list:
    import secrets
    payload = {"mode": "function", "nonce": secrets.token_hex(16), "files": {"solution.py": t.reference},
               "entry_point": t.entry_point, "inputs": t.hidden_inputs, "per_call_s": 2, "child_timeout_s": 60}
    r = await ex.run(payload, timeout_s=70)
    outs = r.result.get("outputs") if r.ok else None
    if outs is None:
        raise RuntimeError(f"reference run failed for {t.id}: {r.stderr_tail[-300:]} {r.result}")
    # dec/enc round trip normalises the encoding; inputs where the reference raised are dropped
    return [enc(dec(o["ok"])) if "ok" in o else None for o in outs]
