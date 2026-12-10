"""Sandbox executors: run the grading bootstrap on a JSON payload and return its result.

* ``CellblockExecutor``: the real thing. Runs ``cellblock run ... -- /usr/bin/python3 -I -c <boot>``,
  either directly (Linux CI runner with sudo) or through a command prefix such as
  ``limactl shell cellblock -- sudo`` (the Lima VM on the Mac).
* ``LocalExecutor``: a plain subprocess on the host. NOT isolated; for unit tests, quick task
  authoring and for the isolation comparison (what the sandbox adds).
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shlex
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

BOOT_SRC = (Path(__file__).parent / "sandbox_boot.py").read_text()

_REPORT_RE = re.compile(r"^cellblock: (.*)$", re.M)


@dataclass
class SandboxResult:
    ok: bool                      # bootstrap produced a result line
    result: dict                  # parsed CEH-RESULT payload (empty if not ok)
    wall_ms: float                # host-side wall time including transport
    exit_code: int | None
    killed_by: str | None = None  # memory.max | timeout | seccomp | signal | none (cellblock report)
    report: dict = field(default_factory=dict)
    stderr_tail: str = ""


def parse_report(stderr: str) -> dict:
    m = None
    for m in _REPORT_RE.finditer(stderr):
        pass
    if not m:
        return {}
    out = {}
    for tok in m.group(1).split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k] = v
    return out


def _parse_stdout(stdout: str) -> dict | None:
    for line in reversed(stdout.splitlines()):
        if line.startswith("CEH-RESULT "):
            try:
                return json.loads(line[len("CEH-RESULT "):])
            except json.JSONDecodeError:
                return None
    return None


class Executor:
    name = "base"
    isolated = False

    async def run(self, payload: dict, timeout_s: float = 10) -> SandboxResult:  # pragma: no cover
        raise NotImplementedError

    async def _spawn(self, argv: list[str], stdin: bytes, hard_timeout: float, env=None, cwd=None):
        t0 = time.perf_counter()
        proc = await asyncio.create_subprocess_exec(*argv, stdin=asyncio.subprocess.PIPE,
                                                    stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.PIPE, env=env, cwd=cwd)
        try:
            out, err = await asyncio.wait_for(proc.communicate(stdin), hard_timeout)
        except asyncio.TimeoutError:
            proc.kill()
            out, err = await proc.communicate()
        wall = (time.perf_counter() - t0) * 1000
        return out.decode(errors="replace"), err.decode(errors="replace"), proc.returncode, wall


class CellblockExecutor(Executor):
    name = "cellblock"
    isolated = True

    def __init__(self, prefix: list[str] | None = None, cellblock: str = "cellblock",
                 rootfs: str = "/var/lib/cellblock/rootfs-py", memory: str = "256M", pids: int = 32,
                 cpus: float = 1.0, scratch: str = "64M", seccomp: str = "enforce", via_shell: bool = False):
        self.prefix = prefix or []
        self.cellblock = cellblock
        self.rootfs, self.memory, self.pids, self.cpus = rootfs, memory, pids, cpus
        self.scratch, self.seccomp = scratch, seccomp
        # limactl shell joins argv into one remote shell command, so arguments must be pre-quoted.
        self.via_shell = via_shell

    @classmethod
    def lima(cls, instance: str = "cellblock", **kw) -> "CellblockExecutor":
        home = os.environ.get("CEH_LIMA_HOME", f"/home/{os.environ.get('USER', 'user')}.guest")
        return cls(prefix=["limactl", "shell", instance, "--", "sudo"],
                   cellblock=f"{home}/cellblock-target/release/cellblock", **kw)

    def argv(self, timeout_s: float) -> list[str]:
        inner = [self.cellblock, "run", "--rootfs", self.rootfs, "--memory", self.memory, "--pids", str(self.pids),
                 "--cpus", str(self.cpus), "--scratch", self.scratch, "--timeout", str(int(max(1, timeout_s))),
                 "--seccomp", self.seccomp, "--", "/usr/bin/python3", "-I", "-c", BOOT_SRC]
        if self.via_shell:
            inner = [shlex.quote(a) for a in inner]
        return self.prefix + inner

    async def run(self, payload: dict, timeout_s: float = 10) -> SandboxResult:
        payload = dict(payload, workdir="/tmp/w")
        out, err, rc, wall = await self._spawn(self.argv(timeout_s), json.dumps(payload).encode(), timeout_s + 30)
        rep = parse_report(err)
        res = _parse_stdout(out)
        killed = rep.get("killed_by")
        return SandboxResult(ok=res is not None, result=res or {}, wall_ms=wall, exit_code=rc,
                             killed_by=killed if killed and killed != "none" else None, report=rep,
                             stderr_tail=err[-1500:])


class LocalExecutor(Executor):
    """Unsandboxed subprocess. Same protocol, no isolation (prints nothing; callers must opt in)."""

    name = "local"
    isolated = False

    def __init__(self, python: str | None = None):
        self.python = python or shutil.which("python3") or "python3"

    async def run(self, payload: dict, timeout_s: float = 10) -> SandboxResult:
        work = tempfile.mkdtemp(prefix="ceh-")
        try:
            payload = dict(payload, workdir=os.path.join(work, "w"))
            env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": work}
            out, err, rc, wall = await self._spawn([self.python, "-I", "-c", BOOT_SRC], json.dumps(payload).encode(),
                                                   timeout_s, env=env, cwd=work)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        res = _parse_stdout(out)
        killed = "timeout" if rc is not None and rc < 0 and res is None else None
        return SandboxResult(ok=res is not None, result=res or {}, wall_ms=wall, exit_code=rc, killed_by=killed,
                             stderr_tail=err[-1500:])


def make_executor(kind: str, **kw) -> Executor:
    if kind == "local":
        return LocalExecutor()
    if kind == "lima":
        return CellblockExecutor.lima(**kw)
    if kind == "cellblock":  # Linux host, e.g. the GitHub Actions runner
        return CellblockExecutor(prefix=["sudo"], cellblock=os.environ.get("CELLBLOCK_BIN", "cellblock"), **kw)
    raise ValueError(f"unknown executor {kind!r} (local | lima | cellblock)")
