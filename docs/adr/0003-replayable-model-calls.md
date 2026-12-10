# ADR 0003: Record every model call; grade from the record

Status: accepted, 2026-12-09

## Context
Model calls are the slowest, most expensive and least reproducible part of an eval. Grader, sandbox and task
fixes happen after runs, and re-running the model to check them changes the samples.

## Decision
All model calls go through `ClaudeCLI` with an append-only JSONL cache keyed by
sha256(model alias, system prompt, user prompt, tag). Run modes: `live` (call on miss), `replay` (never call;
a miss becomes a failed attempt with an "agent error" and does not crash the run), `fresh` (call and
overwrite). The cache is committed, so CI can re-grade the published runs without any model access.

## Consequences
- `ceh regrade` and `ceh run --llm replay` reproduce published results exactly. CI checks this on every
  push, inside cellblock.
- The repair agent's first call has the same key as the single-shot agent's call for that task, so both
  agents start from the *same* first answer. That makes "+repair vs single" a clean paired comparison of the
  repair loop alone. It also means the two runs are not independent samples.
- Cache keys use the model *alias* ("haiku"); the resolved model ID (e.g. `claude-haiku-5-5`) is stored in
  each record and in every attempt, so a silent alias upgrade shows up in results.
