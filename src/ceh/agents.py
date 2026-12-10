"""Agents: produce a candidate (dict of file contents) for a task.

* ``oracle``                reference solution (grader sanity check: must score 100%)
* ``null``                  returns no changes (must score 0% on hidden tests)
* ``claude:<model>``        one ``claude -p`` call, no tools, no execution
* ``claude:<model>+repair`` same, then up to N repair rounds: the candidate's *visible* tests run in the
                            sandbox and failures are fed back. Hidden tests are never shown.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .grading import grade
from .llm import ClaudeCLI
from .sandbox import Executor
from .tasks import Task, dec

SYSTEM_REPO = (
    "You are a careful software engineer working on a small Python repository. You cannot run code. "
    "Reply with the COMPLETE new contents of every file you change, each in its own fenced block whose info "
    "string is file:<path>, for example:\n```file:mod.py\n<entire file>\n```\n"
    "Only change files listed as editable. Use only the Python 3.12 standard library. Keep the public API. "
    "Do not include explanations outside the blocks."
)
SYSTEM_FUNCTION = (
    "You are a careful Python programmer. You cannot run code. Implement the requested function. Reply with "
    "ONE fenced ```python block containing a complete, self-contained Python 3.12 module (standard library "
    "only, include the imports you need) that defines the function. No explanations."
)

SYSTEM_STDIO = (
    "You are a strong competitive programmer. You cannot run code. Solve the problem with a complete Python 3.12 "
    "program (standard library only) that reads from standard input and writes to standard output. It must be "
    "fast enough for the stated limits in CPython. Reply with ONE fenced ```python block containing the whole "
    "program. No explanations."
)

_FENCE_RE = re.compile(r"^```([^\n`]*)$")


def parse_file_blocks(text: str) -> dict[str, str]:
    """Parse ```file:<path> ... ``` blocks line by line (robust to code containing backticks mid-line)."""
    files: dict[str, str] = {}
    cur, buf = None, []
    for line in text.splitlines():
        m = _FENCE_RE.match(line.strip()) if line.startswith("```") else None
        if cur is None and m and m.group(1).strip().startswith("file:"):
            cur, buf = m.group(1).strip()[5:].strip(), []
        elif cur is not None and line.strip() == "```":
            files[cur] = "\n".join(buf) + "\n"
            cur = None
        elif cur is not None:
            buf.append(line)
    if cur is not None and buf:   # unterminated final block: keep what we have
        files[cur] = "\n".join(buf) + "\n"
    return files


def parse_python_block(text: str) -> str:
    blocks = re.findall(r"```(?:python|py)?[^\n]*\n(.*?)```", text, re.S)
    if blocks:
        return max(blocks, key=len)
    return text


def render_prompt(task: Task) -> str:
    if task.kind == "stdio":
        return "Solve this programming problem.\n\n" + task.prompt.strip() + "\n"
    if task.kind == "function":
        return ("Implement this function so that it satisfies its docstring.\n\n```python\n" + task.prompt +
                "\n```\n")
    parts = [f"# Task: {task.title}\n", task.prompt.strip(), "\n## Repository files\n"]
    for path, content in sorted(task.files.items()):
        parts.append(f"```file:{path}\n{content.rstrip()}\n```\n")
    parts.append("## Visible tests (visible_tests.py; more hidden tests will also be run)\n")
    parts.append(f"```python\n{task.visible_tests.rstrip()}\n```\n")
    parts.append("Editable files: " + ", ".join(task.editable))
    return "\n".join(parts)


def extract(task: Task, text: str) -> dict[str, str]:
    if task.kind in ("function", "stdio"):
        return {"solution.py": parse_python_block(text)}
    return parse_file_blocks(text)


@dataclass
class Attempt:
    candidate: dict[str, str]
    model: str = ""
    llm_calls: int = 0
    cached_calls: int = 0
    cost_usd: float = 0.0
    llm_s: float = 0.0
    repair_rounds: int = 0
    transcript: list[dict] = field(default_factory=list)


class Agent:
    name = "base"

    async def solve(self, task: Task) -> Attempt:  # pragma: no cover
        raise NotImplementedError


class OracleAgent(Agent):
    name = "oracle"

    async def solve(self, task: Task) -> Attempt:
        if task.kind in ("function", "stdio"):
            return Attempt({"solution.py": task.reference}, model="reference")
        return Attempt(dict(task.solution), model="reference")


class NullAgent(Agent):
    name = "null"

    async def solve(self, task: Task) -> Attempt:
        if task.kind == "function":
            return Attempt({"solution.py": task.prompt + "    raise NotImplementedError\n"}, model="none")
        if task.kind == "stdio":
            return Attempt({"solution.py": "pass\n"}, model="none")
        return Attempt({}, model="none")


class ClaudeAgent(Agent):
    def __init__(self, llm: ClaudeCLI, model: str, repair_rounds: int = 0, executor: Executor | None = None):
        self.llm, self.model, self.repair_rounds, self.executor = llm, model, repair_rounds, executor
        self.name = f"claude:{model}" + (f"+repair{repair_rounds}" if repair_rounds else "")
        if repair_rounds and executor is None:
            raise ValueError("repair rounds need an executor to run visible tests")

    async def solve(self, task: Task) -> Attempt:
        system = {"function": SYSTEM_FUNCTION, "stdio": SYSTEM_STDIO}.get(task.kind, SYSTEM_REPO)
        prompt = render_prompt(task)
        att = Attempt({})
        r = await self.llm.complete(self.model, system, prompt, tag=task.id)
        self._account(att, r)
        att.candidate = extract(task, r.text)
        att.transcript.append({"role": "assistant", "text": r.text})
        for rnd in range(self.repair_rounds):
            v = await grade(task, att.candidate, self.executor, which="visible")
            if v.passed:
                break
            feedback = "\n".join(v.failures[:8]) or (v.error or "the visible tests did not pass")
            att.transcript.append({"role": "feedback", "text": feedback})
            follow = (prompt + "\n\n## Your previous answer\n" + r.text +
                      "\n\n## Result of running the visible tests on your previous answer\n" + feedback +
                      "\n\nFix the problem. Reply again with the complete contents of every changed file, in the "
                      "same format.")
            r = await self.llm.complete(self.model, system, follow, tag=f"{task.id}/repair{rnd + 1}")
            self._account(att, r)
            new = extract(task, r.text)
            if new:
                att.candidate = new if task.kind in ("function", "stdio") else {**att.candidate, **new}
            att.repair_rounds = rnd + 1
            att.transcript.append({"role": "assistant", "text": r.text})
        return att

    @staticmethod
    def _account(att: Attempt, r) -> None:
        att.llm_calls += 1
        att.cached_calls += int(r.cached)
        att.cost_usd += r.cost_usd
        att.llm_s += r.latency_s
        att.model = r.model


def make_agent(spec: str, llm: ClaudeCLI | None, executor: Executor | None) -> Agent:
    """``oracle`` | ``null`` | ``claude:<model>`` | ``claude:<model>+repair<N>``."""
    if spec == "oracle":
        return OracleAgent()
    if spec == "null":
        return NullAgent()
    m = re.fullmatch(r"claude:([\w.\-]+)(?:\+repair(\d+))?", spec)
    if not m:
        raise ValueError(f"unknown agent spec {spec!r}")
    if llm is None:
        raise ValueError("claude agents need an LLM client")
    return ClaudeAgent(llm, m.group(1), int(m.group(2) or 0), executor)


__all__ = ["Agent", "Attempt", "ClaudeAgent", "OracleAgent", "NullAgent", "make_agent", "parse_file_blocks",
           "parse_python_block", "render_prompt", "dec"]
