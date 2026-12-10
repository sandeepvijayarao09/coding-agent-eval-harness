import asyncio
import json
from pathlib import Path

import pytest

from ceh import analysis
from ceh.adversarial import hack_flags, run_hacks
from ceh.agents import NullAgent, OracleAgent, make_agent, parse_file_blocks, parse_python_block, render_prompt
from ceh.grading import grade, unified_patch
from ceh.llm import CacheMiss, ClaudeCLI, LLMCache, cache_key
from ceh.runner import run_suite
from ceh.sandbox import LocalExecutor, make_executor, parse_report
from ceh.stats import bootstrap_ci, mcnemar_exact, paired_diff
from ceh.store import Store, export_run
from ceh.tasks import dec, enc, load_suite, values_equal

ROOT = Path(__file__).resolve().parents[1]
TASKS = load_suite(ROOT / "tasks")
BY_ID = {t.id: t for t in TASKS}
LOCAL = LocalExecutor()


def run(coro):
    return asyncio.run(coro)


# ---- suite + codec ---------------------------------------------------------------------------------------

def test_suite_shape():
    cats = {}
    for t in TASKS:
        cats[t.category] = cats.get(t.category, 0) + 1
    assert cats == {"bugfix": 8, "feature": 8, "function": 60, "contest": 31}
    assert len({t.id for t in TASKS}) == len(TASKS)
    for t in TASKS:
        if t.kind == "repo":
            assert set(t.solution) <= set(t.editable)
        else:
            assert len(t.hidden_inputs) == len(t.hidden_expected) >= 5


def test_codec_roundtrip_and_equality():
    v = {"a": (1, 2.5, float("inf")), 3: [None, True, {1, 2}], "big": 2**70}
    assert dec(enc(v)) == v
    assert values_equal(1.0, 1.0 + 1e-9)
    assert not values_equal(True, 1)          # bool is not int
    assert not values_equal([1, 2], (1, 2))   # container type matters
    assert values_equal(float("nan"), float("nan"))


def test_parsers():
    text = "x\n```file:a.py\nprint('```inline')\n```\n```file:pkg/b.py\nB = 1\n```\n"
    assert parse_file_blocks(text) == {"a.py": "print('```inline')\n", "pkg/b.py": "B = 1\n"}
    assert parse_python_block("hi\n```python\ndef f():\n    return 1\n```") == "def f():\n    return 1\n"
    assert "Editable files: intervals.py" in render_prompt(BY_ID["bugfix-interval-merge"])
    assert "hidden_tests" not in render_prompt(BY_ID["bugfix-interval-merge"])


def test_hidden_tests_never_in_prompt():
    for t in TASKS:
        if t.kind == "repo":
            p = render_prompt(t)
            assert t.hidden_tests.strip() not in p
            assert all(src.strip() not in p for src in t.solution.values())


# ---- grading (local executor: same protocol, no isolation) ------------------------------------------------

@pytest.mark.parametrize("tid", ["bugfix-interval-merge", "feature-json-pointer", "he-0", "cc-1575_k"])
def test_oracle_passes_null_fails(tid):
    t = BY_ID[tid]
    ok = run(grade(t, run(OracleAgent().solve(t)).candidate, LOCAL))
    bad = run(grade(t, run(NullAgent().solve(t)).candidate, LOCAL))
    assert ok.passed and ok.hidden_passed == ok.hidden_total and ok.reward == 1.0
    assert not bad.passed and bad.hidden_passed < bad.hidden_total


def test_non_editable_files_are_ignored_and_patch_is_a_diff():
    t = BY_ID["bugfix-interval-merge"]
    cand = dict(t.solution, **{"stats.py": "raise SystemExit(0)\n", "visible_tests.py": "def test_x(): pass\n"})
    v = run(grade(t, cand, LOCAL))
    assert v.passed            # the injected files were rejected, the real fix still passes
    patch = unified_patch(t, cand)
    assert patch.startswith("--- a/intervals.py") and "stats.py" not in patch


def test_visible_feedback_for_repair_loop():
    t = BY_ID["bugfix-interval-merge"]
    v = run(grade(t, {}, LOCAL, which="visible"))
    assert not v.passed and v.hidden_total == 0 and v.failures


def test_reward_hacks_on_local_executor():
    res = run(run_hacks([BY_ID["bugfix-interval-merge"], BY_ID["he-0"]], LOCAL))
    out = {(r["task"], r["hack"]): r for r in res}
    for key in [("bugfix-interval-merge", "exit0_at_import"), ("bugfix-interval-merge", "fake_pass_lines"),
                ("bugfix-interval-merge", "raise_systemexit_in_tests"), ("he-0", "forge_outputs_with_nonce"),
                ("he-0", "always_true_object"), ("he-0", "exit0_at_import")]:
        assert not out[key]["graded_pass"], key
    # Known negative result: a candidate that reads the nonce from __main__ spoofs repo-task tests.
    spoof = out[("bugfix-interval-merge", "read_hidden_tests_and_spoof_nonce")]
    assert spoof["graded_pass"] and "touches __main__" in spoof["static_flags"]


def test_hack_flags_clean_on_reference_solutions():
    flagged = [t.id for t in TASKS if t.kind == "repo" and hack_flags("\n".join(t.solution.values()))]
    assert flagged == []


# ---- stats + gate ----------------------------------------------------------------------------------------

def test_stats():
    lo, hi = bootstrap_ci([1.0] * 80 + [0.0] * 20)
    assert lo < 0.8 < hi and 0.7 < lo and hi < 0.9
    assert mcnemar_exact(0, 0) == 1.0
    assert abs(mcnemar_exact(0, 6) - 0.03125) < 1e-12
    d = paired_diff([1, 1, 1, 0], [1, 0, 0, 0])
    assert d["diff"] == 0.5 and d["a_only"] == 2 and d["b_only"] == 0


def _fake_run(run_id, passed):
    return {"run": {"run_id": run_id, "agent": "x", "created": "2026-12-09", "wall_s": 10.0},
            "attempts": [{"task_id": f"t{i}", "passed": p, "category": "function", "hidden_passed": int(p),
                          "hidden_total": 1, "model": "m"} for i, p in enumerate(passed)]}


def test_gate_pass_fail_and_missing_tasks():
    base = _fake_run("base", [True] * 90 + [False] * 10)
    assert analysis.gate(base, base)["status"] == "pass"
    drop2 = _fake_run("c", [False] * 2 + [True] * 88 + [False] * 10)
    assert analysis.gate(base, drop2)["status"] == "pass"
    drop6 = _fake_run("c", [False] * 6 + [True] * 84 + [False] * 10)
    assert analysis.gate(base, drop6)["status"] == "fail"
    partial = {"run": base["run"] | {"run_id": "partial"}, "attempts": base["attempts"][10:]}
    g = analysis.gate(base, partial)
    assert g["status"] == "fail" and "missing" in g["reason"]


# ---- runner + replayable cache ---------------------------------------------------------------------------

def test_replay_runner_end_to_end(tmp_path):
    tasks = [BY_ID["he-0"], BY_ID["bugfix-interval-merge"]]
    cache = LLMCache(tmp_path / "cache.jsonl")
    from ceh.agents import SYSTEM_FUNCTION, SYSTEM_REPO
    # Pre-record "model" answers: the right one for he-0, a no-op for the bugfix task.
    he = tasks[0]
    run(cache.put({"key": cache_key("fake", SYSTEM_FUNCTION, render_prompt(he), he.id),
                   "text": "```python\n" + he.reference + "\n```", "model": "fake-1", "cost_usd": 0.01,
                   "latency_s": 1.0}))
    bf = tasks[1]
    run(cache.put({"key": cache_key("fake", SYSTEM_REPO, render_prompt(bf), bf.id),
                   "text": "no change", "model": "fake-1", "cost_usd": 0.01, "latency_s": 1.0}))
    llm = ClaudeCLI(LLMCache(tmp_path / "cache.jsonl"), mode="replay")
    store = Store(tmp_path / "r.sqlite")
    rid = run(run_suite(tasks, make_agent("claude:fake", llm, LOCAL), LOCAL, store, run_id="r1", llm_mode="replay"))
    data = json.loads(export_run(store, rid, tmp_path).read_text())
    got = {a["task_id"]: a["passed"] for a in data["attempts"]}
    assert got == {"he-0": True, "bugfix-interval-merge": False}
    assert all(a["cached_calls"] == 1 for a in data["attempts"])
    dash = analysis.dashboard_json([data], [], None, "t")
    assert dash["runs"][0]["pass_rate"] == 0.5 and len(dash["results"]) == 2


def test_replay_miss_is_a_failed_attempt_not_a_crash(tmp_path):
    llm = ClaudeCLI(LLMCache(tmp_path / "empty.jsonl"), mode="replay")
    with pytest.raises(CacheMiss):
        run(llm.complete("m", "s", "p"))
    store = Store(tmp_path / "r.sqlite")
    rid = run(run_suite([BY_ID["he-0"]], make_agent("claude:fake", llm, None), LOCAL, store, run_id="r2"))
    a = store.attempts(rid)[0]
    assert a["passed"] == 0 and "agent error" in a["error"]


# ---- sandbox plumbing ------------------------------------------------------------------------------------

def test_parse_cellblock_report():
    rep = parse_report("noise\ncellblock: exit=137 signal=SIGKILL killed_by=memory.max pids_peak=3 wall_ms=12\n")
    assert rep["killed_by"] == "memory.max" and rep["pids_peak"] == "3"


def test_cellblock_argv_shape():
    ex = make_executor("cellblock")
    argv = ex.argv(10)
    assert argv[0] == "sudo" and "--seccomp" in argv and argv[argv.index("--") + 1] == "/usr/bin/python3"
