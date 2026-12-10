"""Parallel runner: solve every task with an agent, grade on hidden tests in the sandbox, store results.

Two independent limits: ``concurrency`` caps tasks in flight (model calls run inside), and the
``LimitedExecutor`` caps concurrent sandboxes (shared by final grading and repair-loop visible runs), so
slow model calls never starve the sandbox and a burst of grading never exceeds the VM's cores.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from datetime import datetime, timezone

from .agents import Agent
from .grading import grade, unified_patch
from .sandbox import Executor, SandboxResult
from .store import Store
from .tasks import Task


class LimitedExecutor(Executor):
    def __init__(self, inner: Executor, limit: int):
        self.inner, self.sem = inner, asyncio.Semaphore(limit)
        self.name, self.isolated = inner.name, inner.isolated
        self.runs = 0

    async def run(self, payload: dict, timeout_s: float = 10) -> SandboxResult:
        async with self.sem:
            self.runs += 1
            return await self.inner.run(payload, timeout_s)


def suite_digest(tasks: list[Task]) -> str:
    return hashlib.sha256("".join(t.id + t.digest() for t in tasks).encode()).hexdigest()[:12]


async def run_suite(tasks: list[Task], agent: Agent, executor: Executor, store: Store, run_id: str | None = None,
                    concurrency: int = 8, sandbox_limit: int = 4, llm_mode: str = "live", notes: dict | None = None,
                    progress=None) -> str:
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    run_id = run_id or f"{agent.name.replace(':', '-')}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    ex = LimitedExecutor(executor, sandbox_limit)
    sem = asyncio.Semaphore(concurrency)
    done = 0
    t_start = time.perf_counter()

    async def one(task: Task):
        nonlocal done
        async with sem:
            t0 = time.perf_counter()
            error = None
            try:
                att = await agent.solve(task)
            except Exception as e:  # noqa: BLE001 - an agent failure is a failed attempt, not a crashed run
                from .agents import Attempt
                att, error = Attempt({}), f"agent error: {e}"[:500]
            solve_ms = (time.perf_counter() - t0) * 1000
            v = await grade(task, att.candidate, ex, which="hidden")
            store.add_attempt(run_id=run_id, task_id=task.id, task_digest=task.digest(), category=task.category,
                              difficulty=task.difficulty, passed=int(v.passed and error is None),
                              hidden_passed=v.hidden_passed, hidden_total=v.hidden_total,
                              visible_passed=v.visible_passed, visible_total=v.visible_total, grade_ms=v.wall_ms,
                              solve_ms=solve_ms, killed_by=v.killed_by, error=error or v.error, model=att.model,
                              llm_calls=att.llm_calls, cached_calls=att.cached_calls, cost_usd=att.cost_usd,
                              llm_s=att.llm_s, repair_rounds=att.repair_rounds,
                              patch=unified_patch(task, att.candidate), candidate=att.candidate,
                              transcript=att.transcript)
            done += 1
            if progress:
                progress(done, len(tasks), task.id, v)

    await asyncio.gather(*(one(t) for t in tasks))
    wall = time.perf_counter() - t_start
    store.add_run(run_id=run_id, agent=agent.name, created=created, executor=executor.name, llm_mode=llm_mode,
                  n_tasks=len(tasks), wall_s=round(wall, 3), concurrency=concurrency, suite_digest=suite_digest(tasks),
                  notes=dict(notes or {}, sandbox_limit=sandbox_limit, sandbox_runs=ex.runs))
    return run_id
