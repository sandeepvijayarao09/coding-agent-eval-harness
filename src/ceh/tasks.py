"""Task schema and loaders.

Two task kinds share one dataclass:

* ``repo``: a small starting repository, an issue-style prompt, visible tests (shown to the agent) and hidden
  tests (never shown). The agent returns new contents for files in ``editable``. Graded by running every
  test function in the sandbox; pass = all hidden and visible tests pass. Layout: ``tasks/repo/<id>/``.
* ``stdio``: a contest problem; the program reads stdin and writes stdout. Graded by comparing
  whitespace-separated tokens of stdout outside the sandbox (``tasks/contest/*.jsonl``).
* ``function``: write one function (HumanEval+-style). Visible = a few examples with expected outputs;
  hidden = many inputs whose expected outputs stay outside the sandbox. Graded by output comparison.
  Stored as one JSONL file built by ``ceh build-humaneval``.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

REQUIRED_REPO_KEYS = {"id", "kind", "category", "difficulty", "title", "prompt", "editable", "timeout_s"}


@dataclass
class Task:
    id: str
    kind: str                     # repo | function
    category: str                 # bugfix | feature | function
    prompt: str
    difficulty: str | None = None
    title: str | None = None
    timeout_s: float = 10
    # repo tasks
    files: dict[str, str] = field(default_factory=dict)
    editable: list[str] = field(default_factory=list)
    visible_tests: str = ""
    hidden_tests: str = ""
    solution: dict[str, str] = field(default_factory=dict)
    # function tasks
    entry_point: str = ""
    visible_io: list[dict] = field(default_factory=list)   # [{"args": enc, "expected": enc}]
    hidden_inputs: list = field(default_factory=list)      # [enc args]
    hidden_expected: list = field(default_factory=list)    # [enc output]
    reference: str = ""                                    # reference solution module source
    source: str = ""

    def digest(self) -> str:
        """Content hash: changes whenever anything the grader or agent sees changes."""
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:12]


def load_repo_task(d: Path) -> Task:
    meta = json.loads((d / "task.json").read_text())
    missing = REQUIRED_REPO_KEYS - meta.keys()
    if missing:
        raise ValueError(f"{d}: task.json missing {sorted(missing)}")
    files = {str(p.relative_to(d / "repo")): p.read_text() for p in sorted((d / "repo").rglob("*")) if p.is_file()}
    sol_dir = d / "solution"
    solution = ({str(p.relative_to(sol_dir)): p.read_text() for p in sorted(sol_dir.rglob("*")) if p.is_file()}
                if sol_dir.exists() else {})
    return Task(id=meta["id"], kind="repo", category=meta["category"], prompt=meta["prompt"],
                difficulty=meta["difficulty"], title=meta["title"], timeout_s=float(meta["timeout_s"]),
                files=files, editable=list(meta["editable"]), visible_tests=(d / "visible_tests.py").read_text(),
                hidden_tests=(d / "hidden_tests.py").read_text(), solution=solution, source=str(d))


def load_function_tasks(path: Path) -> list[Task]:
    out = []
    for line in path.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            out.append(Task(**r))
    return out


def load_suite(root: Path, ids: list[str] | None = None, categories: list[str] | None = None,
               limit: int | None = None) -> list[Task]:
    """Load every task under ``root`` (``root/repo/*/task.json`` and ``root/function/*.jsonl``)."""
    tasks: list[Task] = []
    for d in sorted((root / "repo").glob("*/")):
        if (d / "task.json").exists():
            tasks.append(load_repo_task(d))
    for f in sorted(root.glob("*/*.jsonl")):
        tasks.extend(load_function_tasks(f))
    if ids:
        want = set(ids)
        tasks = [t for t in tasks if t.id in want]
    if categories:
        tasks = [t for t in tasks if t.category in categories]
    seen = set()
    for t in tasks:
        if t.id in seen:
            raise ValueError(f"duplicate task id {t.id}")
        seen.add(t.id)
    return tasks[:limit] if limit else tasks


# ---- value codec shared with sandbox_boot (keep in sync) -------------------------------------------------

def enc(v, depth: int = 0):
    if depth > 50:
        raise ValueError("too deep")
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, int):
        return v if abs(v) < 2**53 else {"__int__": str(v)}
    if isinstance(v, float):
        if math.isnan(v):
            return {"__float__": "nan"}
        if math.isinf(v):
            return {"__float__": "inf" if v > 0 else "-inf"}
        return v
    if isinstance(v, tuple):
        return {"__tuple__": [enc(x, depth + 1) for x in v]}
    if isinstance(v, list):
        return [enc(x, depth + 1) for x in v]
    if isinstance(v, (set, frozenset)):
        return {"__set__": sorted((enc(x, depth + 1) for x in v), key=repr)}
    if isinstance(v, dict):
        return {"__dict__": [[enc(k, depth + 1), enc(x, depth + 1)] for k, x in v.items()]}
    return {"__repr__": repr(v)[:200]}


def dec(v):
    if isinstance(v, list):
        return [dec(x) for x in v]
    if isinstance(v, dict):
        if "__tuple__" in v:
            return tuple(dec(x) for x in v["__tuple__"])
        if "__set__" in v:
            return set(dec(x) for x in v["__set__"])
        if "__dict__" in v:
            return {dec(k): dec(x) for k, x in v["__dict__"]}
        if "__float__" in v:
            return float(v["__float__"])
        if "__int__" in v:
            return int(v["__int__"])
        if "__repr__" in v:
            return ("__repr__", v["__repr__"])
    return v


def values_equal(a, b, rel: float = 1e-6, abs_tol: float = 1e-9) -> bool:
    """Equality used for function tasks: exact, except floats compare with a small tolerance.

    bool and int are kept apart (True != 1) and list vs tuple are kept apart, like a strict ``==`` on
    types would; HumanEval reference outputs are type-stable, so a wrong container type is a wrong answer.
    """
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, float) or isinstance(b, float):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            if math.isnan(a) and math.isnan(b):
                return True
            return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)
        return False
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(values_equal(x, y, rel, abs_tol) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(values_equal(a[k], b[k], rel, abs_tol) for k in a)
    return a == b
