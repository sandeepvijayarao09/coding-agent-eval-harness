#!/usr/bin/env python3
"""Validate every hand-written repo task under tasks/repo/.

Stdlib only.  Run from the project root:

    python3 scripts/validate_repo_tasks.py [task-id ...]

For each task the starting repo is copied to a temp dir and every test function of
visible_tests.py and hidden_tests.py is run in its own fresh, isolated interpreter
(``python -I`` with cwd = the temp dir and the temp dir on sys.path[0]).  The
solution/ files are then overlaid on a second copy and the tests run again.

Checks (any failure -> non-zero exit):
  * task.json has every key with a valid value; id matches the directory and category prefix
  * repo/ has 2-4 .py modules totalling 40-200 lines
  * visible tests: 1-3 functions; hidden tests: 6-12; no name overlap
  * solution/ only contains files listed in ``editable``
  * the reference passes 100% of visible + hidden tests
  * the starting repo fails at least one hidden test and at least one visible test
"""
from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = ROOT / "tasks" / "repo"

REQUIRED_KEYS = ("id", "kind", "category", "difficulty", "title", "prompt", "editable", "timeout_s")
CATEGORIES = ("bugfix", "feature")
DIFFICULTIES = ("easy", "medium", "hard")

RUNNER = r'''
import importlib.util
import sys

work, test_file, name = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, work)
spec = importlib.util.spec_from_file_location("_task_tests", test_file)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
getattr(mod, name)()
print("__TEST_PASSED__")
'''


def test_names(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [n.name for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")]


def run_one(runner: Path, work: Path, test_file: Path, name: str, timeout: float) -> bool:
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(runner), str(work), str(test_file), name],
            cwd=str(work), capture_output=True, text=True, timeout=timeout,
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONHASHSEED": "random"},
        )
    except subprocess.TimeoutExpired:
        return False
    return proc.returncode == 0 and proc.stdout.strip().endswith("__TEST_PASSED__")


def run_suite(task_dir: Path, overlay: bool, runner: Path, scratch: Path, timeout: float,
              visible: list[str], hidden: list[str]) -> dict[str, dict[str, bool]]:
    work = Path(tempfile.mkdtemp(prefix="work-", dir=scratch))
    shutil.copytree(task_dir / "repo", work, dirs_exist_ok=True)
    if overlay:
        sol = task_dir / "solution"
        for f in sol.rglob("*"):
            if f.is_file():
                dest = work / f.relative_to(sol)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest)
    tests_dir = Path(tempfile.mkdtemp(prefix="tests-", dir=scratch))
    results: dict[str, dict[str, bool]] = {}
    for kind, names in (("visible", visible), ("hidden", hidden)):
        tf = tests_dir / f"{kind}_tests.py"
        shutil.copy2(task_dir / f"{kind}_tests.py", tf)
        results[kind] = {n: run_one(runner, work, tf, n, timeout) for n in names}
    return results


def validate(task_dir: Path, runner: Path, scratch: Path) -> dict:
    problems: list[str] = []
    row = {"id": task_dir.name, "category": "?", "difficulty": "?", "n_visible": 0, "n_hidden": 0,
           "start_hidden": "-", "ref": "-", "problems": problems}
    try:
        meta = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        problems.append(f"task.json unreadable: {exc}")
        return row
    for key in REQUIRED_KEYS:
        if key not in meta:
            problems.append(f"task.json missing {key!r}")
    if problems:
        return row
    row["category"], row["difficulty"] = meta["category"], meta["difficulty"]
    if meta["id"] != task_dir.name:
        problems.append("id does not match directory name")
    if meta["kind"] != "repo":
        problems.append("kind must be 'repo'")
    if meta["category"] not in CATEGORIES:
        problems.append(f"bad category {meta['category']!r}")
    elif not meta["id"].startswith(meta["category"] + "-"):
        problems.append("id prefix does not match category")
    if meta["difficulty"] not in DIFFICULTIES:
        problems.append(f"bad difficulty {meta['difficulty']!r}")
    if not all(c.islower() or c.isdigit() or c == "-" for c in meta["id"]):
        problems.append("id must be lowercase-hyphen")
    if not isinstance(meta["title"], str) or not meta["title"].strip():
        problems.append("empty title")
    if not isinstance(meta["prompt"], str) or len(meta["prompt"].strip()) < 80:
        problems.append("prompt missing or too short")
    if not isinstance(meta["timeout_s"], (int, float)) or isinstance(meta["timeout_s"], bool) \
            or not 0 < meta["timeout_s"] <= 120:
        problems.append("timeout_s must be a number in (0, 120]")
    editable = meta["editable"]
    if not isinstance(editable, list) or not editable or not all(isinstance(e, str) for e in editable):
        problems.append("editable must be a non-empty list of paths")
        editable = []

    repo = task_dir / "repo"
    if not repo.is_dir():
        problems.append("repo/ missing")
        return row
    py_files = [p for p in repo.rglob("*.py")]
    n_lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in py_files)
    if not 2 <= len(py_files) <= 4:
        problems.append(f"repo has {len(py_files)} .py modules (want 2-4)")
    if not 40 <= n_lines <= 200:
        problems.append(f"repo .py total {n_lines} lines (want 40-200)")
    for e in editable:
        if not (repo / e).is_file() and not (task_dir / "solution" / e).is_file():
            problems.append(f"editable {e!r} not found")

    sol = task_dir / "solution"
    sol_files = [str(f.relative_to(sol)) for f in sol.rglob("*") if f.is_file()] if sol.is_dir() else []
    if not sol_files:
        problems.append("solution/ missing or empty")
    for f in sol_files:
        if f not in editable:
            problems.append(f"solution file {f!r} not in editable")

    try:
        visible = test_names(task_dir / "visible_tests.py")
        hidden = test_names(task_dir / "hidden_tests.py")
    except (OSError, SyntaxError) as exc:
        problems.append(f"cannot read tests: {exc}")
        return row
    row["n_visible"], row["n_hidden"] = len(visible), len(hidden)
    if not 1 <= len(visible) <= 3:
        problems.append(f"{len(visible)} visible tests (want 1-3)")
    if not 6 <= len(hidden) <= 12:
        problems.append(f"{len(hidden)} hidden tests (want 6-12)")
    for names, label in ((visible, "visible"), (hidden, "hidden")):
        if len(set(names)) != len(names):
            problems.append(f"duplicate {label} test names")
    overlap = set(visible) & set(hidden)
    if overlap:
        problems.append(f"visible/hidden name overlap: {sorted(overlap)}")

    timeout = float(meta["timeout_s"])
    start = run_suite(task_dir, False, runner, scratch, timeout, visible, hidden)
    ref = run_suite(task_dir, True, runner, scratch, timeout, visible, hidden)
    s_vis, s_hid = sum(start["visible"].values()), sum(start["hidden"].values())
    r_vis, r_hid = sum(ref["visible"].values()), sum(ref["hidden"].values())
    row["start_hidden"] = f"{s_hid}/{len(hidden)}"
    row["start_visible"] = f"{s_vis}/{len(visible)}"
    row["ref"] = f"{r_vis + r_hid}/{len(visible) + len(hidden)}"
    failed_ref = [n for k in ("visible", "hidden") for n, ok in ref[k].items() if not ok]
    if failed_ref:
        problems.append(f"reference fails: {failed_ref}")
    if hidden and s_hid == len(hidden):
        problems.append("starting repo passes every hidden test")
    if visible and s_vis == len(visible):
        problems.append(f"starting repo passes every visible test ({meta['category']} needs >=1 failing)")
    return row


def main(argv: list[str]) -> int:
    if not TASKS_DIR.is_dir():
        print(f"no task dir {TASKS_DIR}")
        return 2
    dirs = sorted(d for d in TASKS_DIR.iterdir() if d.is_dir())
    if argv:
        dirs = [d for d in dirs if d.name in argv]
    if not dirs:
        print("no tasks found")
        return 2
    with tempfile.TemporaryDirectory(prefix="validate-repo-tasks-") as tmp:
        scratch = Path(tmp)
        runner = scratch / "_runner.py"
        runner.write_text(RUNNER, encoding="utf-8")
        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
            rows = list(pool.map(lambda d: validate(d, runner, scratch), dirs))

    header = ("id", "category", "difficulty", "n_visible", "n_hidden", "start_visible", "start_hidden", "ref", "status")
    table: list[tuple[str, ...]] = [header]
    for r in rows:
        table.append((r["id"], r["category"], r["difficulty"], str(r["n_visible"]), str(r["n_hidden"]),
                      r.get("start_visible", "-"), r["start_hidden"], r["ref"], "OK" if not r["problems"] else "FAIL"))
    widths = [max(len(row[i]) for row in table) for i in range(len(header))]
    for i, row in enumerate(table):
        print("  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip())
        if i == 0:
            print("  ".join("-" * w for w in widths))
    bad = [r for r in rows if r["problems"]]
    for r in bad:
        for p in r["problems"]:
            print(f"[{r['id']}] {p}")
    cats = {c: sum(r["category"] == c for r in rows) for c in CATEGORIES}
    diffs = {d: sum(r["difficulty"] == d for r in rows) for d in DIFFICULTIES}
    print(f"\n{len(rows)} tasks, {len(rows) - len(bad)} ok, {len(bad)} failing | "
          + " ".join(f"{k}={v}" for k, v in {**cats, **diffs}.items()))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
