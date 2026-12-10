# Eval results dashboard (`web/`)

Static Next.js (App Router, `output: 'export'`) + TypeScript dashboard that compares coding-agent eval runs.
All data is read **at build time**; the output in `out/` is plain HTML/CSS/JS that can be hosted anywhere
(GitHub Pages, S3, nginx). No UI framework, no chart library — charts are inline SVG.

## Build

```bash
cd web
npm install
npm test          # Vitest unit tests for lib/data.ts
npm run build     # static export -> web/out/
npx serve out     # (optional) preview locally
```

### Where the data comes from

The page loads one JSON file at build time, first match wins:

1. `$RUNS_JSON` (path, relative to `web/` or absolute)
2. `web/public/data/runs.json` — written by the Python harness exporter
3. `web/fixtures/sample-runs.json` — **fake** sample data (`"sample": true`, shown with a banner)

```bash
RUNS_JSON=../results/runs.json npm run build
```

Because `public/` is copied into the export, the raw file is also served at `<basePath>/data/runs.json`.

### Deploy under a base path

For hosting at a sub-path (e.g. GitHub Pages project site `https://user.github.io/coding-agent-eval-harness/`):

```bash
NEXT_BASE_PATH=/coding-agent-eval-harness npm run build
```

This sets Next's `basePath` and `assetPrefix`; `trailingSlash: true` makes `out/index.html` work on static hosts.
Upload the contents of `out/` to the sub-path. (For GitHub Pages also add an empty `out/.nojekyll` so `_next/`
is served.)

## Page sections

1. Header — title, generation time, sample-data banner when `sample` is true.
2. Runs table (sortable) — agent, model, #tasks, pass rate with 95% CI, tasks/hour, cost, wall time.
3. SVG bar charts — overall pass rate per run with CI whiskers; grouped per-category chart with a selector.
4. Pairwise comparisons — A vs B diff (pp) with CI, p-value, discordant counts; rows highlighted when CI excludes 0.
5. Regression gate card — pass/fail, drop and CI vs `max_drop`, reason.
6. Task × run matrix — green pass / amber partial (some hidden tests passed) / red fail / grey missing; tooltip
   shows hidden test counts and `killed_by`; filter by category and “only tasks where runs disagree”.

## `runs.json` schema

Rates are floats in `0..1`; CIs are `[lo, hi]` 95% intervals in the same units.

```jsonc
{
  "generated": "ISO time",
  "title": "string",
  "sample": false,                 // true = fixture / fake data -> banner
  "runs": [{
    "run_id": "str", "agent": "str", "model": "str", "created": "ISO",
    "n_tasks": 20, "pass_rate": 0.7, "ci": [0.48, 0.85],
    "by_category": { "bugfix": { "n": 7, "pass_rate": 0.71, "ci": [0.36, 0.92] } },
    "tasks_per_hour": 12.3,         // or null
    "cost_usd": 1.23,               // or null
    "wall_s": 5400.0                // or null
  }],
  "tasks": [{ "task_id": "bugfix/x", "category": "bugfix", "difficulty": "easy|null", "title": "str|null" }],
  "results": [{
    "run_id": "str", "task_id": "str", "passed": true,
    "hidden_passed": 3, "hidden_total": 4,
    "wall_ms": 12345.0, "killed_by": "timeout|null", "cost_usd": 0.01
  }],
  "comparisons": [{
    "a": "run_id", "b": "run_id",
    "diff": 0.15,                   // pass_rate(a) - pass_rate(b)
    "ci": [-0.05, 0.35], "p_value": 0.2, "n_tasks": 20,
    "a_only": 4, "b_only": 1         // discordant tasks
  }],
  "gate": null | {
    "baseline": "run_id", "candidate": "run_id",
    "drop": 0.2, "ci": [-0.02, 0.42], "max_drop": 0.05,
    "status": "pass|fail", "reason": "str"
  }
}
```

Missing `by_category` entries are recomputed from `results` (Wilson CI); missing optional numbers render as `—`.

## Layout

```
app/            layout.tsx, page.tsx (server component, reads JSON via fs), globals.css
components/     CIBarChart (SVG), CategoryChart, RunsTable, TaskMatrix (client components)
lib/types.ts    schema types
lib/data.ts     pure helpers: formatting, sorting, per-category aggregation, matrix, colours
lib/load.ts     build-time loader (fs)
lib/data.test.ts
fixtures/sample-runs.json   fake sample data
```
