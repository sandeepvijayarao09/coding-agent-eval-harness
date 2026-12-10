"""Raise the per-test timeout of contest tasks whose reference solution is slow (>= 1/4 of the limit).

cc-1598_f's human reference needs 4.2 s on the M5 Pro VM and timed out on GitHub's x86 runner at 6 s.
New per-test limit = max(6, 4 x the reference's slowest test, rounded up). Run once after building.
"""
import json
import math
import sys
from pathlib import Path

path = Path("tasks/contest/code_contests.jsonl")
slow = {"cc-1598_f": 4.167}   # measured by scripts/contest_timing.py (seconds, slowest test)
rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
for r in rows:
    if r["id"] in slow:
        new = max(6, math.ceil(4 * slow[r["id"]]))
        print(f"{r['id']}: timeout_s {r['timeout_s']} -> {new}")
        r["timeout_s"] = new
path.write_text("".join(json.dumps(r) + "\n" for r in rows))
