import type {
  CI,
  CategoryStat,
  CellStatus,
  Comparison,
  MatrixCell,
  MatrixRow,
  Result,
  Run,
  RunsData,
  SortKey,
  Task,
} from './types';

// ---------- formatting ----------

const isNum = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x);

/** 0.625 -> "62.5%" */
export function formatPct(x: number | null | undefined, digits = 1): string {
  if (!isNum(x)) return '—';
  return `${(x * 100).toFixed(digits)}%`;
}

/** (0.625, [0.55, 0.7]) -> "62.5% [55.0, 70.0]" */
export function formatCI(rate: number | null | undefined, ci: CI | null | undefined, digits = 1): string {
  const head = formatPct(rate, digits);
  if (!isNum(rate) || !ci || ci.length !== 2 || !isNum(ci[0]) || !isNum(ci[1])) return head;
  return `${head} [${(ci[0] * 100).toFixed(digits)}, ${(ci[1] * 100).toFixed(digits)}]`;
}

function signedPP(v: number, digits: number): string {
  const t = (v * 100).toFixed(digits);
  if (Number(t) === 0) return (0).toFixed(digits);
  return v > 0 ? `+${t}` : t;
}

/** Signed percentage-point difference: (0.05, [-0.02, 0.12]) -> "+5.0 pp [-2.0, +12.0]" */
export function formatDiff(diff: number, ci?: CI | null, digits = 1): string {
  const head = `${signedPP(diff, digits)} pp`;
  return ci ? `${head} [${signedPP(ci[0], digits)}, ${signedPP(ci[1], digits)}]` : head;
}

export function formatPValue(p: number | null | undefined): string {
  if (!isNum(p)) return '—';
  if (p < 0.001) return '<0.001';
  return p.toFixed(3);
}

export function formatCost(usd: number | null | undefined): string {
  if (!isNum(usd)) return '—';
  return usd < 1 ? `$${usd.toFixed(3)}` : `$${usd.toFixed(2)}`;
}

export function formatNumber(x: number | null | undefined, digits = 1): string {
  if (!isNum(x)) return '—';
  return x.toFixed(digits);
}

/** seconds -> "1h 02m", "3m 05s", "42.0s" */
export function formatDuration(seconds: number | null | undefined): string {
  if (!isNum(seconds)) return '—';
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const total = Math.round(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const pad = (n: number) => String(n).padStart(2, '0');
  return h > 0 ? `${h}h ${pad(m)}m` : `${m}m ${pad(s)}s`;
}

/** ISO -> "2026-12-09 17:00 UTC" (deterministic; no locale dependence at build time). */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${d.toISOString().slice(0, 16).replace('T', ' ')} UTC`;
}

// ---------- statistics ----------

export function ciExcludesZero(ci: CI | null | undefined): boolean {
  if (!ci) return false;
  return ci[0] > 0 || ci[1] < 0;
}

/** Wilson score interval for k successes out of n. */
export function wilsonCI(k: number, n: number, z = 1.96): CI {
  if (n <= 0) return [0, 1];
  const p = k / n;
  const d = 1 + (z * z) / n;
  const c = (p + (z * z) / (2 * n)) / d;
  const h = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d;
  return [Math.max(0, c - h), Math.min(1, c + h)];
}

// ---------- runs ----------

export function runLabel(run: Pick<Run, 'agent' | 'model'> & { run_id?: string }): string {
  // Two runs can share an agent + model (e.g. two samples), so prefer the unique run id.
  return run.run_id ? `${run.run_id} · ${run.model}` : `${run.agent} · ${run.model}`;
}

export function runById(data: Pick<RunsData, 'runs'>, id: string): Run | undefined {
  return data.runs.find((r) => r.run_id === id);
}

/** Stable sort; null values always sort last regardless of direction. */
export function sortRuns(runs: Run[], key: SortKey, dir: 'asc' | 'desc' = 'desc'): Run[] {
  const sign = dir === 'asc' ? 1 : -1;
  return runs
    .map((r, i) => ({ r, i }))
    .sort((x, y) => {
      const a = x.r[key] as string | number | null;
      const b = y.r[key] as string | number | null;
      if (a === null && b === null) return x.i - y.i;
      if (a === null) return 1;
      if (b === null) return -1;
      const c = typeof a === 'string' ? a.localeCompare(String(b)) : (a as number) - (b as number);
      return c !== 0 ? c * sign : x.i - y.i;
    })
    .map((o) => o.r);
}

// ---------- categories ----------

export function categories(data: Pick<RunsData, 'tasks' | 'runs'>): string[] {
  const s = new Set<string>();
  data.tasks.forEach((t) => s.add(t.category));
  data.runs.forEach((r) => Object.keys(r.by_category ?? {}).forEach((c) => s.add(c)));
  return [...s].sort();
}

/** Per-category stats for one run computed from raw results (fallback when by_category is missing). */
export function aggregateByCategory(
  results: Result[],
  tasks: Task[],
  runId: string,
): Record<string, CategoryStat> {
  const cat = new Map(tasks.map((t) => [t.task_id, t.category]));
  const acc: Record<string, { n: number; k: number }> = {};
  for (const r of results) {
    if (r.run_id !== runId) continue;
    const c = cat.get(r.task_id) ?? 'uncategorized';
    acc[c] ??= { n: 0, k: 0 };
    acc[c].n += 1;
    if (r.passed) acc[c].k += 1;
  }
  const out: Record<string, CategoryStat> = {};
  for (const [c, { n, k }] of Object.entries(acc)) {
    out[c] = { n, pass_rate: n ? k / n : 0, ci: wilsonCI(k, n) };
  }
  return out;
}

/** stats[category][run_id] -> stat (run.by_category first, else computed from results). */
export function categoryStats(data: RunsData): Record<string, Record<string, CategoryStat | null>> {
  const out: Record<string, Record<string, CategoryStat | null>> = {};
  const computed = new Map<string, Record<string, CategoryStat>>();
  for (const c of categories(data)) {
    out[c] = {};
    for (const run of data.runs) {
      let stat: CategoryStat | undefined = run.by_category?.[c];
      if (!stat) {
        if (!computed.has(run.run_id)) {
          computed.set(run.run_id, aggregateByCategory(data.results, data.tasks, run.run_id));
        }
        stat = computed.get(run.run_id)![c];
      }
      out[c][run.run_id] = stat ?? null;
    }
  }
  return out;
}

// ---------- task x run matrix ----------

export function cellStatus(r: Result | null | undefined): CellStatus {
  if (!r) return 'missing';
  if (r.passed) return 'pass';
  if (r.hidden_passed > 0 && r.hidden_total > 0) return 'partial';
  return 'fail';
}

/** True when the present results don't all agree on pass/fail. */
export function runsDisagree(results: (Result | null | undefined)[]): boolean {
  const present = results.filter((r): r is Result => !!r);
  if (present.length < 2) return false;
  return present.some((r) => r.passed !== present[0].passed);
}

export function cellTooltip(task: Task, run: Run | undefined, r: Result | null): string {
  const head = `${task.task_id} — ${run ? runLabel(run) : '?'}`;
  if (!r) return `${head}\nno result`;
  const lines = [head, `${r.passed ? 'PASS' : 'FAIL'} · hidden tests ${r.hidden_passed}/${r.hidden_total}`];
  if (r.killed_by) lines.push(`killed by: ${r.killed_by}`);
  if (isNum(r.wall_ms)) lines.push(`wall: ${formatDuration(r.wall_ms / 1000)}`);
  if (isNum(r.cost_usd)) lines.push(`cost: ${formatCost(r.cost_usd)}`);
  return lines.join('\n');
}

export interface MatrixOptions {
  /** null / '' / 'all' = every category */
  category?: string | null;
  onlyDisagree?: boolean;
}

export function buildMatrix(data: RunsData, opts: MatrixOptions = {}): MatrixRow[] {
  const idx = new Map<string, Result>();
  for (const r of data.results) idx.set(`${r.run_id}\u0000${r.task_id}`, r);
  const cat = opts.category && opts.category !== 'all' ? opts.category : null;
  const tasks = [...data.tasks].sort(
    (a, b) => a.category.localeCompare(b.category) || a.task_id.localeCompare(b.task_id),
  );
  const rows: MatrixRow[] = [];
  for (const task of tasks) {
    if (cat && task.category !== cat) continue;
    const cells: MatrixCell[] = data.runs.map((run) => {
      const result = idx.get(`${run.run_id}\u0000${task.task_id}`) ?? null;
      return { run_id: run.run_id, status: cellStatus(result), result };
    });
    const disagree = runsDisagree(cells.map((c) => c.result));
    if (opts.onlyDisagree && !disagree) continue;
    rows.push({ task, cells, disagree });
  }
  return rows;
}

// ---------- comparisons ----------

export function significantComparisons(cs: Comparison[]): Comparison[] {
  return cs.filter((c) => ciExcludesZero(c.ci));
}

// ---------- colours ----------

export const STATUS_COLORS: Record<CellStatus, string> = {
  pass: '#2e9e5b',
  fail: '#d64545',
  partial: '#e8a33d',
  missing: '#d9dde3',
};

export function statusColor(s: CellStatus): string {
  return STATUS_COLORS[s];
}

const PALETTE = ['#3b6fd8', '#e07b39', '#2e9e8f', '#9b59b6', '#c9475f', '#7a8a2e', '#5d6d7e', '#d4a017'];

export function runColor(index: number): string {
  const n = PALETTE.length;
  return PALETTE[((index % n) + n) % n];
}

/** Traffic-light colour for a pass rate: >=75% green, >=50% amber, else red. */
export function passRateColor(rate: number | null | undefined): string {
  if (!isNum(rate)) return STATUS_COLORS.missing;
  if (rate >= 0.75) return STATUS_COLORS.pass;
  if (rate >= 0.5) return STATUS_COLORS.partial;
  return STATUS_COLORS.fail;
}

// ---------- normalization ----------

/** Fill defaults so partially-populated exports still render. */
export function normalizeData(raw: Partial<RunsData>): RunsData {
  return {
    generated: raw.generated ?? '',
    title: raw.title ?? 'Coding agent eval results',
    sample: raw.sample ?? false,
    runs: (raw.runs ?? []).map((r) => ({
      ...r,
      by_category: r.by_category ?? {},
      tasks_per_hour: r.tasks_per_hour ?? null,
      cost_usd: r.cost_usd ?? null,
      wall_s: r.wall_s ?? null,
    })),
    tasks: (raw.tasks ?? []).map((t) => ({ ...t, difficulty: t.difficulty ?? null, title: t.title ?? null })),
    results: raw.results ?? [],
    comparisons: raw.comparisons ?? [],
    gate: raw.gate ?? null,
  };
}
