# Design doc: sandboxed coding-agent eval harness

Status: implemented (v0.1). Author: Sai Sandeep Kumar Vijayarao. Last updated 2026-12-09.

## 1. Problem

The question is "how good is this coding agent (model + scaffold), and did my change make it better or
worse?" Answering it takes four things that are easy to get wrong:

1. **Isolation.** Agent output is untrusted code. Running it on the eval host risks the host, other runs and
   the result itself (a candidate that edits the grader can pass).
2. **Grading the agent cannot see or game.** Hidden tests have to stay hidden, and a pass has to mean the code
   is correct, not that it printed "PASS" or exited 0.
3. **Uncertainty.** On 100 tasks, a 3-point difference is usually noise. Results without confidence
   intervals cause wrong decisions.
4. **Reproducibility and cost.** Model calls are slow, cost money and are not deterministic. Re-running a
   whole eval to check a grader fix wastes both and still doesn't give the same numbers.

## 2. Goals

- Run any agent on a mixed suite of coding tasks (repo bug fixes, repo features, function synthesis,
  competitive programming) with tasks in flight in parallel.
- Run every candidate inside **cellblock** (my Rust namespace + seccomp + cgroups sandbox), with hidden tests
  graded in the sandbox and expected outputs kept outside it where the task type allows.
- Report pass rates with bootstrap CIs, paired comparisons between agents (bootstrap CI + exact McNemar),
  and a CI regression gate.
- Make every model call replayable: record once, re-grade forever (`--llm replay`).
- Measure throughput and isolation on real runs, and publish negative results.

## 3. Non-goals

- Agents that use tools inside the sandbox (multi-turn shells, SWE-agent style). The repair agent gets
  visible-test feedback from the harness, but the model never runs commands. Interface is ready for it
  (an agent is just `async solve(task) -> Attempt`); see "Future work".
- Distributed execution across machines. One host, one Linux VM, asyncio concurrency.
- Being a leaderboard. 107 tasks is a regression suite and a demo of the method, not a ranking.
- Languages other than Python for candidate code.

## 4. Architecture

```text
 ceh run --agent claude:sonnet           (macOS host, asyncio)
 │
 ├─ load_suite(tasks/)        repo/*/task.json   function/*.jsonl   contest/*.jsonl
 ├─ for each task (Semaphore: --concurrency, default 8)
 │    agent.solve(task)
 │      └─ ClaudeCLI.complete()  ── cache hit? ──► recorded response (cache/llm_calls.jsonl)
 │                                └ miss ──► `claude -p --tools "" ...` (Semaphore: --llm-concurrency)
 │      └─ (+repair) grade(which="visible") ─► sandbox ─► failures fed back, one more model call
 │    grade(task, candidate, which="hidden")
 │      └─ LimitedExecutor (Semaphore: --sandbox-limit, default 4)
 │           └─ CellblockExecutor: limactl shell cellblock -- sudo cellblock run --rootfs rootfs-py
 │                --memory 256M --pids 32 --cpus 1 --timeout N --seccomp enforce
 │                -- /usr/bin/python3 -I -c <sandbox_boot.py>      (payload JSON on stdin)
 │                     boot (trusted parent) ─► child interpreter runs candidate + tests
 │                     prints "CEH-RESULT {...}"; cellblock prints its report line on stderr
 ├─ Store (SQLite runs/*.sqlite)  ─► export results/runs/<run_id>.json (patch, candidate, transcript)
 └─ ceh report / ceh gate  ─► results/summary.md, web/public/data/runs.json ─► Next.js dashboard
```

### 4.1 Task schema

One `Task` dataclass, three kinds (see `src/ceh/tasks.py`):

| kind | source | agent sees | hidden part | pass means |
|---|---|---|---|---|
| `repo` (bugfix / feature) | 16 hand-written mini repos | issue text, all repo files, visible tests, editable list | `hidden_tests.py` (6-12 tests each) | all visible + hidden test functions pass |
| `function` | 60 HumanEval+ problems | signature + docstring | 40+ inputs per task; expected outputs never enter the sandbox | every output equals the reference output |
| `stdio` (contest) | 31 CodeContests problems, Codeforces rating 1900-3500 | statement | up to 15 private/generated tests; expected outputs stay outside | stdout tokens match on every test |

Each task has a content digest (`Task.digest()`), stored with every attempt, so a result can always be traced
to the exact task version it was graded against.

### 4.2 Grading protocol and what it defends against

The bootstrap (`sandbox_boot.py`) is the only trusted code in the sandbox and never imports candidate code.

- **function / stdio:** the child returns the candidate's outputs; the harness compares them with the
  reference outside the sandbox. A candidate cannot forge a pass without producing the right answers, even if
  it takes over the child process completely (tested: forged result lines, `__eq__` that always returns True,
  early exit).
- **repo:** test functions are assertion-based, so they must run next to the candidate. The child reads a
  per-run nonce from a pipe *before* importing anything, and only `<nonce> PASS <name>` lines count; the
  denominator comes from the task source, not from what the sandbox reports. This stops printed fake PASS
  lines, `os._exit(0)`, `SystemExit` and builtins patching (all tested). It does **not** stop a candidate
  that reads the nonce out of the runner's memory (`__main__.nonce`) and prints PASS lines itself: measured,
  not caught (see §7). Every attempt is therefore also run through a static scan (`hack_flags`) that flags
  harness-targeting code, and flagged attempts are listed in reports.

### 4.3 Concurrency

Two separate limits, because the bottlenecks differ: model calls are slow and remote (latency-bound, so
high concurrency helps), sandboxes are CPU-bound on a 4-vCPU VM. A task holds a `--concurrency` slot for its
whole life; each sandbox run additionally takes a `--sandbox-limit` slot, including repair-loop visible runs.

### 4.4 Statistics

- Pass rate CI: percentile bootstrap over tasks (10,000 resamples, fixed seed).
- Agent vs agent: paired over the same tasks; bootstrap CI of the difference + exact McNemar p on the
  discordant pairs.
- Gate (`ceh gate`): candidate fails if its pass rate drops more than `--max-drop` (default 5 points) **or**
  the paired 95% CI of the drop excludes 0. Baseline tasks the candidate skipped count as failures.

## 5. Alternatives considered

| decision | chosen | alternatives | why |
|---|---|---|---|
| Sandbox | cellblock (namespaces + seccomp + cgroups v2, ~1 ms start) in a Lima VM | Docker per run; Firecracker microVMs; gVisor; no sandbox (subprocess) | Docker adds ~300-500 ms per run and a daemon; Firecracker is stronger (separate kernel) but needs a rootfs image pipeline and snapshotting to be fast; subprocess has no isolation (measured: 6/6 escape probes succeed). cellblock is my own and already passes 19 escape tests. Kernel bugs are the accepted risk (ADR 0001). |
| Where expected outputs live | outside the sandbox whenever the task type allows | ship expected outputs in and assert inside | the in-sandbox approach lets a hijacked child forge results. Only repo tasks still need in-sandbox assertions. |
| Transport | `limactl shell` (SSH ControlMaster, ~40 ms) per run | a long-running executor daemon in the VM | simpler, no extra service to secure; the 40 ms is small next to model latency. A daemon is the first thing to build if grading becomes the bottleneck (ADR 0002). |
| Model access | `claude -p` CLI with tools disabled | Anthropic SDK with an API key | uses the existing subscription login; the CLI reports cost and resolved model ID. Downside: no temperature control, so samples are not independent draws at a set temperature. |
| Cache format | append-only JSONL keyed by sha256(model, system, prompt, tag) | SQLite; content-addressed blobs | git-friendly diffs, trivially mergeable, easy to commit for CI replay. Results go to SQLite because they are queried. |
| Uncertainty | bootstrap + McNemar | normal approximation (Wald); Bayesian beta posteriors | Wald intervals collapse at 0%/100% pass rates, which happen per category. Bootstrap needs no distributional assumption and handles paired designs directly. |
| Repo-task patch format | the agent returns whole files; the harness computes a unified diff | the agent writes a unified diff | LLM-written diffs often fail to apply (line counts, context). Whole files are reliable at this repo size, and the stored artifact is still a real diff. |
| Contest checker | exact token comparison, excluding problems that need a special checker | port Codeforces checkers | about 30% of problems are excluded, but every remaining verdict is exact. |

## 6. Measured results

See [RESULTS.md](../RESULTS.md); all numbers there come from runs in `results/`.

## 7. Known limitations and negative results

- **Saturation.** Claude Haiku 5.5 passes 98% of the HumanEval+ slice and every repo task on the first
  try. Those slices can't separate strong models; only the contest slice does. They stay in the suite as
  regression canaries (a scaffold bug shows up there first).
- **Contamination.** HumanEval (2021) and CodeContests (2021-22) are public and almost certainly in training
  data. Use the numbers to compare agents relative to each other, not as absolute capability.
- **Nonce theft.** A repo-task candidate that reads `__main__.nonce` spoofs the hidden tests (measured:
  graded as pass). Mitigation now: static flags. Real fix: run each test in a fresh process whose verdict is
  checked outside (e.g. tests return values for outside comparison, like function tasks), or run the
  candidate as a separate process the tests talk to over RPC.
- **No per-call timeout in function tasks inside cellblock.** cellblock's seccomp allowlist has no
  `setitimer` (EPERM), so an infinite loop on one input times out the whole child, and that task loses partial
  credit. Pass/fail is unaffected. Fix: add `setitimer`/`timer_create` to the allowlist upstream.
- **Contest tests are trimmed.** Inputs over 10 KB are dropped to keep payloads small, so efficiency is
  under-tested (a correct O(n^2) solution can pass). Tests that the human reference fails were dropped too,
  since generated tests are sometimes wrong.
- **One sample per task.** The CLI has no temperature or seed control. CIs cover task sampling, not the
  model's sampling variance.
- **Shared kernel.** cellblock is a namespace jail. A kernel exploit through an allowed syscall escapes it;
  Firecracker is the planned fix in cellblock's roadmap.

## 8. Future work

- Tool-using agents: give the agent a sandboxed shell (one cellblock session per turn) and a step budget.
- RL use: `Verdict.reward` (hidden pass fraction) is already a scalar verifier. Batch rollouts through the
  same executor for GRPO-style training on the contest slice.
- An executor daemon in the VM to cut the 40 ms per-run transport, and a warm pool.
- Multiple samples per task with pass@k.
