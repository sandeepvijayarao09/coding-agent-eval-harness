"""Tests that need the real cellblock sandbox. Enabled with CEH_EXECUTOR=lima (Mac) or =cellblock (Linux CI)."""

import asyncio
import os
from pathlib import Path

import pytest

from ceh.adversarial import run_probes
from ceh.agents import OracleAgent
from ceh.grading import grade
from ceh.sandbox import make_executor
from ceh.tasks import load_suite

KIND = os.environ.get("CEH_EXECUTOR")
pytestmark = pytest.mark.skipif(KIND not in ("lima", "cellblock"), reason="set CEH_EXECUTOR=lima|cellblock")
ROOT = Path(__file__).resolve().parents[1]


def test_oracle_passes_inside_cellblock():
    ex = make_executor(KIND)
    tasks = {t.id: t for t in load_suite(ROOT / "tasks")}
    for tid in ["bugfix-interval-merge", "he-0"]:
        t = tasks[tid]
        v = asyncio.run(grade(t, asyncio.run(OracleAgent().solve(t)).candidate, ex))
        assert v.passed, (tid, v)


def test_escape_probes_are_contained():
    probes = asyncio.run(run_probes(make_executor(KIND)))
    assert {p["probe"] for p in probes} >= {"read_host_file", "network_egress", "persist_write", "memory_hog"}
    assert not any(p["escaped"] for p in probes), probes
