"""Model calls through the Claude Code CLI (``claude -p``) with a replayable cache.

Every call is keyed by sha256(model, system, prompt) and appended to a JSONL cache file. Modes:

* ``live``   call the model on a cache miss and record it,
* ``replay`` never call the model; a miss raises ``CacheMiss`` (CI and reproductions use this),
* ``fresh``  always call the model and overwrite (to sample a second, independent run).

Recorded runs can therefore be re-graded bit-for-bit later, e.g. after a grader or sandbox change.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path


class CacheMiss(RuntimeError):
    pass


@dataclass
class LLMResponse:
    text: str
    model: str            # resolved model id reported by the CLI
    cost_usd: float
    latency_s: float
    cached: bool
    key: str


def cache_key(model: str, system: str, prompt: str, tag: str = "") -> str:
    return hashlib.sha256(json.dumps([model, system, prompt, tag]).encode()).hexdigest()


class LLMCache:
    def __init__(self, path: Path):
        self.path = path
        self.mem: dict[str, dict] = {}
        if path.exists():
            for line in path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    self.mem[r["key"]] = r
        self._lock = asyncio.Lock()

    def get(self, key: str) -> dict | None:
        return self.mem.get(key)

    async def put(self, rec: dict) -> None:
        async with self._lock:
            self.mem[rec["key"]] = rec
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a") as f:
                f.write(json.dumps(rec) + "\n")


class ClaudeCLI:
    """Thin async wrapper around ``claude -p`` with no tools, no MCP and no session persistence."""

    def __init__(self, cache: LLMCache, mode: str = "live", timeout_s: float = 240, retries: int = 2,
                 concurrency: int = 6, binary: str = "claude"):
        self.cache, self.mode, self.timeout_s, self.retries = cache, mode, timeout_s, retries
        self.sem = asyncio.Semaphore(concurrency)
        self.binary = binary
        self.calls = 0

    async def complete(self, model: str, system: str, prompt: str, tag: str = "") -> LLMResponse:
        key = cache_key(model, system, prompt, tag)
        hit = self.cache.get(key)
        if hit and self.mode != "fresh":
            return LLMResponse(hit["text"], hit["model"], hit["cost_usd"], hit["latency_s"], True, key)
        if self.mode == "replay":
            raise CacheMiss(f"no cached response for key {key[:12]} (model={model}, tag={tag})")
        last = None
        for attempt in range(self.retries + 1):
            try:
                async with self.sem:
                    rec = await self._call(model, system, prompt)
                rec.update(key=key, req_model=model, tag=tag, ts=time.time())
                await self.cache.put(rec)
                self.calls += 1
                return LLMResponse(rec["text"], rec["model"], rec["cost_usd"], rec["latency_s"], False, key)
            except Exception as e:  # noqa: BLE001 - retried, then re-raised
                last = e
                await asyncio.sleep(2 * (attempt + 1))
        raise RuntimeError(f"claude call failed after {self.retries + 1} tries: {last}")

    async def _call(self, model: str, system: str, prompt: str) -> dict:
        argv = [self.binary, "-p", "--model", model, "--tools", "", "--system-prompt", system,
                "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
                "--output-format", "json"]
        env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY",)}
        t0 = time.perf_counter()
        proc = await asyncio.create_subprocess_exec(*argv, stdin=asyncio.subprocess.PIPE,
                                                    stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.PIPE, env=env)
        try:
            out, err = await asyncio.wait_for(proc.communicate(prompt.encode()), self.timeout_s)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            raise RuntimeError("claude -p timed out")
        dt = time.perf_counter() - t0
        try:
            d = json.loads(out.decode())
        except json.JSONDecodeError:
            raise RuntimeError(f"bad CLI output rc={proc.returncode}: {out[-300:]!r} {err[-300:]!r}")
        if d.get("is_error") or d.get("subtype") != "success":
            raise RuntimeError(f"CLI error: {str(d.get('result'))[:300]}")
        usage = d.get("modelUsage") or {}
        resolved = max(usage, key=lambda m: usage[m].get("outputTokens", 0)) if usage else model
        return {"text": d.get("result", ""), "model": resolved, "cost_usd": float(d.get("total_cost_usd") or 0),
                "latency_s": round(dt, 3), "usage": {m: {k: u.get(k) for k in ("inputTokens", "outputTokens",
                                                                                "cacheReadInputTokens")}
                                                     for m, u in usage.items()}}
