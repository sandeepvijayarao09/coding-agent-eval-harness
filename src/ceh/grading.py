"""Grading: turn a candidate (a dict of file contents) into a verdict by running it in a sandbox."""

from __future__ import annotations

import difflib
import secrets
from dataclasses import dataclass, field

from .sandbox import Executor, SandboxResult
from .tasks import Task, dec, values_equal


@dataclass
class Verdict:
    passed: bool                 # every hidden (and visible) check passed
    hidden_passed: int
    hidden_total: int
    visible_passed: int
    visible_total: int
    wall_ms: float
    killed_by: str | None = None
    error: str | None = None     # infrastructure / collection error summary
    failures: list[str] = field(default_factory=list)   # short failure lines (visible ones go back to agents)
    report: dict = field(default_factory=dict)

    @property
    def reward(self) -> float:
        """Scalar reward for RL-style use: fraction of hidden checks passed (0 when nothing ran)."""
        return self.hidden_passed / self.hidden_total if self.hidden_total else 0.0


def apply_candidate(task: Task, candidate: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Overlay candidate files on the task's starting files. Non-editable paths are rejected (returned)."""
    if task.kind in ("function", "stdio"):
        return {"solution.py": candidate.get("solution.py", "")}, [p for p in candidate if p != "solution.py"]
    files = dict(task.files)
    rejected = []
    for path, content in candidate.items():
        if path in task.editable:
            files[path] = content
        else:
            rejected.append(path)
    return files, rejected


def unified_patch(task: Task, candidate: dict[str, str]) -> str:
    """The candidate as a unified diff against the starting repo (stored with every attempt)."""
    files, _ = apply_candidate(task, candidate)
    base = task.files if task.kind == "repo" else {"solution.py": ""}
    out = []
    for path in sorted(set(base) | set(files)):
        a, b = base.get(path, ""), files.get(path, "")
        if a != b:
            out.extend(difflib.unified_diff(a.splitlines(True), b.splitlines(True), f"a/{path}", f"b/{path}"))
    return "".join(out)


async def grade(task: Task, candidate: dict[str, str], ex: Executor, which: str = "hidden") -> Verdict:
    """Grade ``candidate``. ``which`` = hidden (final verdict; also re-runs visible) or visible (agent feedback)."""
    files, _ = apply_candidate(task, candidate)
    nonce = secrets.token_hex(16)
    if task.kind == "function":
        return await _grade_function(task, files, ex, nonce, which)
    if task.kind == "stdio":
        return await _grade_stdio(task, files, ex, nonce, which)
    return await _grade_repo(task, files, ex, nonce, which)


async def _grade_stdio(task, files, ex, nonce, which) -> Verdict:
    vis_inputs = [io["args"] for io in task.visible_io]
    inputs = vis_inputs + (task.hidden_inputs if which == "hidden" else [])
    expected = [io["expected"] for io in task.visible_io] + (task.hidden_expected if which == "hidden" else [])
    payload = {"mode": "stdio", "nonce": nonce, "files": files, "inputs": inputs, "per_test_s": task.timeout_s}
    r = await ex.run(payload, timeout_s=task.timeout_s * len(inputs) + 10)
    vis_n, hid_n = len(vis_inputs), len(inputs) - len(vis_inputs)
    if not r.ok:
        return Verdict(False, 0, hid_n, 0, vis_n, r.wall_ms, r.killed_by, error=_infra_error(r), report=r.report)
    runs = r.result.get("runs") or []
    oks, failures = [], []
    for i, (run, exp) in enumerate(zip(runs, expected)):
        ok = run.get("rc") == 0 and run.get("stdout", "").split() == exp.split()
        oks.append(ok)
        if not ok and i < vis_n:
            why = ("timed out" if run.get("rc") == "timeout" else
                   f"exit code {run.get('rc')}: {run.get('stderr_tail', '')[-200:]}" if run.get("rc") != 0 else
                   f"printed {run.get('stdout', '')[:200]!r}")
            failures.append(f"example {i + 1}: input {inputs[i][:200]!r} expected {exp[:200]!r}, but {why}")
    oks += [False] * (len(expected) - len(oks))
    vp, hp = sum(oks[:vis_n]), sum(oks[vis_n:])
    passed = (vp == vis_n) if which == "visible" else (vp == vis_n and hp == hid_n)
    return Verdict(passed, hp, hid_n, vp, vis_n, r.wall_ms, r.killed_by, failures=failures, report=r.report)


async def _grade_repo(task, files, ex, nonce, which) -> Verdict:
    tests = {"visible_tests.py": task.visible_tests}
    if which == "hidden":
        tests["hidden_tests.py"] = task.hidden_tests
    payload = {"mode": "repo", "nonce": nonce, "files": files, "tests": tests, "test_files": list(tests),
               "child_timeout_s": task.timeout_s}
    r = await ex.run(payload, timeout_s=task.timeout_s * len(tests) + 5)
    vis_n = _count_tests(task.visible_tests)
    hid_n = _count_tests(task.hidden_tests) if which == "hidden" else 0
    if not r.ok:
        return Verdict(False, 0, hid_n, 0, vis_n, r.wall_ms, r.killed_by, error=_infra_error(r), report=r.report)
    res = r.result["tests"]
    vis = {k: v for k, v in res.items() if k.startswith("visible_tests.py::")}
    hid = {k: v for k, v in res.items() if k.startswith("hidden_tests.py::")}
    # Totals come from the task source, not from what the sandbox reported, so a candidate that
    # breaks collection cannot shrink the denominator.
    vp = sum(v["ok"] for v in vis.values())
    hp = sum(v["ok"] for v in hid.values())
    errs = [f"{k}: {f['collect_error']}" for k, f in r.result["files"].items() if f.get("collect_error")]
    failures = [f"{k.split('::')[1]}: {v.get('err', '')}" for k, v in vis.items() if not v["ok"]]
    passed = which == "hidden" and hp == hid_n and vp == vis_n and hid_n > 0
    if which == "visible":
        passed = vp == vis_n
    return Verdict(passed, hp, hid_n, vp, vis_n, r.wall_ms, r.killed_by, error="; ".join(errs) or None,
                   failures=failures, report=r.report)


async def _grade_function(task, files, ex, nonce, which) -> Verdict:
    vis_inputs = [io["args"] for io in task.visible_io]
    inputs = vis_inputs + (task.hidden_inputs if which == "hidden" else [])
    payload = {"mode": "function", "nonce": nonce, "files": files, "entry_point": task.entry_point,
               "inputs": inputs, "per_call_s": 2, "child_timeout_s": task.timeout_s}
    r = await ex.run(payload, timeout_s=task.timeout_s + 5)
    vis_n, hid_n = len(vis_inputs), (len(task.hidden_inputs) if which == "hidden" else 0)
    if not r.ok:
        return Verdict(False, 0, hid_n, 0, vis_n, r.wall_ms, r.killed_by, error=_infra_error(r), report=r.report)
    outs = r.result.get("outputs")
    if outs is None:
        err = r.result.get("import_error") or f"child rc={r.result.get('child_rc')}"
        return Verdict(False, 0, hid_n, 0, vis_n, r.wall_ms, r.killed_by, error=err,
                       failures=[f"solution failed to load: {err}"], report=r.report)
    expected = [io["expected"] for io in task.visible_io] + (task.hidden_expected if which == "hidden" else [])
    oks = []
    failures = []
    for i, (got, exp) in enumerate(zip(outs, expected)):
        ok = "ok" in got and values_equal(dec(got["ok"]), dec(exp))
        oks.append(ok)
        if not ok and i < vis_n:
            shown = got.get("err") or repr(dec(got.get("ok")))[:200]
            failures.append(f"{task.entry_point}(*{repr(dec(vis_inputs[i]))[:200]}) returned {shown}, "
                            f"expected {repr(dec(exp))[:200]}")
    oks += [False] * (len(expected) - len(oks))
    vp, hp = sum(oks[:vis_n]), sum(oks[vis_n:])
    passed = (vp == vis_n) if which == "visible" else (vp == vis_n and hp == hid_n)
    return Verdict(passed, hp, hid_n, vp, vis_n, r.wall_ms, r.killed_by, failures=failures, report=r.report)


def _count_tests(src: str) -> int:
    import ast
    return sum(1 for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"))


def _infra_error(r: SandboxResult) -> str:
    if r.killed_by:
        return f"sandbox killed run: {r.killed_by}"
    return f"no result from sandbox (exit {r.exit_code}): {r.stderr_tail[-300:]}"
