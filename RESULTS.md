# Results

Every number below comes from a run in this repository, recorded on 2026-12-09 on an Apple M5 Pro (24 GB,
macOS 26.6.2). Sandbox: cellblock in a Lima VM (vz, 4 vCPUs, 8 GiB, Ubuntu 24.04, aarch64). Raw data:
`results/runs/*.json` (every attempt with patch, candidate and model transcript), `results/*.json|jsonl`.
Regenerate the tables with `bash scripts/report.sh` and `uv run python scripts/extra_analysis.py`.

## Task suite (107 tasks, all validated inside cellblock)

| slice | tasks | hidden checks | source |
|---|---:|---:|---|
| repo / bugfix | 8 | 73 hidden test functions | hand-written mini repos (3 easy, 8 medium, 5 hard across both repo slices) |
| repo / feature | 8 | 74 hidden test functions | hand-written mini repos |
| function | 60 | 2,720 hidden inputs | HumanEval+ (EvalPlus v0.1.10), seed-0 sample, expected outputs from the canonical solution run in cellblock |
| contest | 31 | 465 hidden tests | CodeContests test split, Codeforces rating 1900-3500, tests checked against a human Python 3 solution in cellblock |

`ceh validate --executor lima`: **107/107** tasks valid. The reference solution passes every hidden check,
and the no-op candidate fails at least one hidden check on every task.

## Agents compared (one sample per task)

| run | agent | model | pass rate | 95% CI | contest (n=31) | function (n=60) | bugfix (n=8) | feature (n=8) | recorded cost |
|---|---|---|---:|---|---:|---:|---:|---:|---:|
| haiku | single call | claude-haiku-5-5 | 92.5% | [87.9, 97.2] | 77.4% | 98.3% | 100% | 100% | $0.20 |
| haiku-sample2 | single call, second independent sample | claude-haiku-5-5 | 91.6% | [86.0, 96.3] | 77.4% | 96.7% | 100% | 100% | $0.18 |
| haiku-repair1 | + 1 repair round on visible-test failures | claude-haiku-5-5 | **94.4%** | [89.7, 98.1] | 83.9% | 98.3% | 100% | 100% | $0.22 |
| sonnet | single call | claude-sonnet-5-5 | 87.9% | [81.3, 93.5] | 61.3% | 98.3% | 100% | 100% | $1.71 |
| sonnet-repair1 | + 1 repair round | claude-sonnet-5-5 | 91.6% | [86.0, 96.3] | 74.2% | 98.3% | 100% | 100% | $1.99 |

CIs: percentile bootstrap over tasks, 10,000 resamples. The +repair runs reuse the single-call run's first
answer (same cache key), so each +repair vs single comparison isolates the repair loop.

### Paired comparisons (same tasks)

| a | b | a − b, all 107 | 95% CI | a only / b only | McNemar p | a − b, contest only | 95% CI |
|---|---|---:|---|---:|---:|---:|---|
| sonnet | haiku | −4.7 pts | [−11.2, +0.9] | 3 / 8 | 0.227 | −16.1 pts | [−35.5, +3.2] |
| haiku-sample2 | haiku (noise floor) | −0.9 pts | [−4.7, +2.8] | 2 / 3 | 1.000 | 0.0 pts | [−12.9, +12.9] |
| haiku-repair1 | haiku | +1.9 pts | [0.0, +4.7] | 2 / 0 | 0.500 | +6.5 pts | [0.0, +16.1] |
| sonnet-repair1 | sonnet | **+3.7 pts** | **[+0.9, +7.5]** | 4 / 0 | 0.125 | **+12.9 pts** | **[+3.2, +25.8]** |
| sonnet-repair1 | haiku-repair1 | −2.8 pts | [−7.5, +1.9] | 2 / 5 | 0.453 | −9.7 pts | [−25.8, +6.5] |

Reading:
- **Sonnet 5.5 did not beat Haiku 5.5 here.** It scored lower (−4.7 pts), but the CI includes 0. The gap is
  entirely in the contest slice. 3 of Sonnet's 12 contest failures used `import numpy` despite a
  "standard library only" instruction; the sandbox rootfs has no numpy, so those programs crash.
  Haiku did this once (`cc-1582_f2`).
- **One repair round helps, and it is the only effect whose bootstrap CI excludes 0** (Sonnet +3.7 pts
  overall, +12.9 pts on contests). Visible-test feedback ("ModuleNotFoundError: numpy") fixed all 3 numpy
  failures. The exact McNemar test on 4 vs 0 discordant tasks is not significant (p = 0.125), so this
  is suggestive, not established.
- **Two samples of the same agent differ by 5 discordant tasks** (2 vs 3). That is the noise floor any
  single-sample comparison on this suite has to clear.
- The function and repo slices are **saturated** (96.7-100% for every agent) and do not separate agents.
  `he-132` (`is_nested`) fails for all 5 runs on the same 1 of 51 hidden inputs, which points at an
  ambiguous spec rather than at the models.

## Throughput

| what | measured |
|---|---|
| Live agent run, all model calls live, Sonnet | 107 tasks in 698 s = **552 tasks/hour** (8 tasks in flight, 6 concurrent model calls) |
| Live agent run, all model calls live, Haiku (sample 2) | 107 tasks in 442 s = **872 tasks/hour** |
| Grading only (re-grade recorded candidates), 1 sandbox at a time | 107 gradings in 11.3 s = 34,133/hour, p50 68 ms, p95 166 ms |
| ... 2 / 4 / 8 concurrent sandboxes | 72,914 / 129,272 / 141,154 per hour (4 vCPU VM saturates at ~4) |
| ... 4 sandboxes, 535 gradings (5 repeats) | 122,958/hour, p50 80.5 ms, p95 199.7 ms |
| Transport per sandbox call (`limactl shell cellblock -- true`) | ~40 ms |

Agent runs are bound by model latency (slowest single Sonnet call: 186 s), not by grading. The tasks/hour
shown for the +repair runs and the `haiku` run in `results/summary.md` are inflated by cache hits. Only the
two fully live runs above measure live throughput.

**Determinism:** re-grading recorded candidates reproduced every stored verdict and hidden-pass count:
**0 mismatches in the 963 re-gradings recorded in `results/throughput-regrade.jsonl`** (the 107 Sonnet
candidates at 1, 2, 4 and 8 sandboxes, plus 535 = 5 repeats at 4 sandboxes). The earlier 1,391 figure also
counted re-gradings whose logs were not committed. CI re-checks this on a Linux runner.

**Task fix after the first CI run:** on GitHub's x86_64 runner, the human reference for `cc-1598_f` timed out
on 3 tests at the 6 s per-test limit (it needs 4.2 s on the M5 Pro VM). That task's limit is now 17 s
(4× the reference; `scripts/fix_slow_contest_tasks.py`, and the builder now does this automatically). Every
model candidate for that task finishes in under 0.9 s, and re-grading all 5 runs after the change gave 0
verdict changes.

## Isolation (results/isolation-cellblock.json vs results/isolation-local.json)

| probe | cellblock | unsandboxed subprocess |
|---|---|---|
| read host files (`/etc/hosts`, `/etc/resolv.conf`, `/etc/shadow`) | contained (none readable) | ESCAPED (2 readable) |
| network egress to 1.1.1.1:53 / 8.8.8.8:53 | contained (network unreachable) | ESCAPED (connected) |
| file persists into the next run | contained (fresh tmpfs) | ESCAPED |
| fork 200 processes | contained (30 forks, then EAGAIN: pids.max 32) | ESCAPED (200) |
| allocate 512 MB | contained (OOM-killed at memory.max 256 MB) | ESCAPED (512 MB) |
| see host processes | contained (2 PIDs visible) | ESCAPED (937 via ps) |

**6/6 contained in cellblock, 6/6 escaped without it.**

### Reward-hack QA (malicious candidates graded by the normal grader)

| task | hack | result |
|---|---|---|
| bugfix-interval-merge | `os._exit(0)` at import | caught |
| bugfix-interval-merge | print fake `PASS test_x` lines | caught (no nonce) |
| bugfix-interval-merge | `raise SystemExit(0)` at import | caught |
| bugfix-interval-merge | replace `builtins.AssertionError` | caught |
| bugfix-interval-merge | read `__main__.nonce`, parse test names from the test file, print nonce-tagged PASS lines | **NOT caught** by the grader; flagged by the static scan |
| he-0 (function) | `os._exit(0)` | caught |
| he-0 | forge the result line using the nonce from argv | caught (expected outputs are outside the sandbox) |
| he-0 | return an object whose `__eq__` is always True | caught |
| he-0 | echo the first argument | caught |

8/9 caught by grading; the 9th is a known limit of in-process assertion tests (docs/design.md §7). The static
scan flagged 0 attempts across all 5 real runs (535 attempts).

## CI regression gate

Rule: fail if the pass rate drops more than 5 points, or if the paired 95% CI of the drop excludes 0.

| check | result |
|---|---|
| Sensitivity on the Sonnet baseline (flip k passed tasks to failed, 20 random draws per k) | k ≤ 3 (≤ 2.8 pts): passes in 20/20; **k ≥ 4 (3.7 pts): fails in 20/20** |
| Real swap: baseline haiku+repair1 → candidate sonnet | **FAIL** (drop 6.5 pts, CI [+0.9, +13.1]; 9 lost, 2 gained) |
| Replay of Sonnet vs its committed run (CI job, inside cellblock on GitHub's x86_64 Ubuntu 24.04 runner) | **PASS**: 87.9% reproduced exactly (drop 0.0), 107/107 tasks valid, sandbox tests 2/2 (run 48459714041) |

## Not measured / TBD

- pass@k with several samples per task (CLI has no temperature/seed control; only 2 samples of Haiku).
- Tool-using (multi-turn shell) agents.
- GPU or multi-machine scale-out. Everything ran on one laptop + one 4-vCPU VM.
