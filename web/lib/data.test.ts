import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  aggregateByCategory,
  buildMatrix,
  categories,
  categoryStats,
  cellStatus,
  cellTooltip,
  ciExcludesZero,
  formatCI,
  formatCost,
  formatDate,
  formatDiff,
  formatDuration,
  formatPValue,
  formatPct,
  normalizeData,
  passRateColor,
  runColor,
  runsDisagree,
  significantComparisons,
  sortRuns,
  statusColor,
  wilsonCI,
} from './data';
import type { Result, Run, RunsData, Task } from './types';

const fixture: RunsData = normalizeData(
  JSON.parse(readFileSync(fileURLToPath(new URL('../fixtures/sample-runs.json', import.meta.url)), 'utf8')),
);

function run(id: string, extra: Partial<Run> = {}): Run {
  return {
    run_id: id,
    agent: `agent-${id}`,
    model: `model-${id}`,
    created: '2026-01-01T00:00:00Z',
    n_tasks: 4,
    pass_rate: 0.5,
    ci: [0.1, 0.9],
    by_category: {},
    tasks_per_hour: null,
    cost_usd: null,
    wall_s: null,
    ...extra,
  };
}

function res(run_id: string, task_id: string, passed: boolean, hp = passed ? 3 : 0, ht = 3): Result {
  return { run_id, task_id, passed, hidden_passed: hp, hidden_total: ht, wall_ms: 1000, killed_by: null, cost_usd: 0.01 };
}

const tasks: Task[] = [
  { task_id: 'bugfix/a', category: 'bugfix', difficulty: 'easy', title: null },
  { task_id: 'function/b', category: 'function', difficulty: null, title: null },
  { task_id: 'function/c', category: 'function', difficulty: 'hard', title: 'C' },
];

const tiny: RunsData = normalizeData({
  generated: '2026-01-01T00:00:00Z',
  title: 't',
  sample: true,
  runs: [run('r1'), run('r2')],
  tasks,
  results: [
    res('r1', 'bugfix/a', true),
    res('r2', 'bugfix/a', true),
    res('r1', 'function/b', true),
    res('r2', 'function/b', false, 2, 5),
    res('r1', 'function/c', false),
    // r2 has no result for function/c
  ],
  comparisons: [],
  gate: null,
});

describe('formatting', () => {
  it('formats a CI as "62.5% [55.0, 70.0]"', () => {
    expect(formatCI(0.625, [0.55, 0.7])).toBe('62.5% [55.0, 70.0]');
    expect(formatCI(1, [0.6457, 1])).toBe('100.0% [64.6, 100.0]');
    expect(formatCI(0.5, null)).toBe('50.0%');
    expect(formatCI(null, [0, 1])).toBe('—');
  });

  it('formats percentages and signed pp diffs', () => {
    expect(formatPct(0.3333)).toBe('33.3%');
    expect(formatPct(undefined)).toBe('—');
    expect(formatDiff(0.05, [-0.02, 0.12])).toBe('+5.0 pp [-2.0, +12.0]');
    expect(formatDiff(-0.1)).toBe('-10.0 pp');
    expect(formatDiff(0)).toBe('0.0 pp');
    expect(formatDiff(-0.0001)).toBe('0.0 pp');
  });

  it('formats p-values, cost, duration and dates', () => {
    expect(formatPValue(0.0156)).toBe('0.016');
    expect(formatPValue(0.0001)).toBe('<0.001');
    expect(formatPValue(null)).toBe('—');
    expect(formatCost(0.0123)).toBe('$0.012');
    expect(formatCost(12.345)).toBe('$12.35');
    expect(formatCost(null)).toBe('—');
    expect(formatDuration(42)).toBe('42.0s');
    expect(formatDuration(185)).toBe('3m 05s');
    expect(formatDuration(3720)).toBe('1h 02m');
    expect(formatDuration(null)).toBe('—');
    expect(formatDate('2026-12-09T17:00:00Z')).toBe('2026-12-09 17:00 UTC');
    expect(formatDate('not a date')).toBe('not a date');
  });
});

describe('statistics', () => {
  it('detects CIs that exclude zero', () => {
    expect(ciExcludesZero([0.01, 0.3])).toBe(true);
    expect(ciExcludesZero([-0.3, -0.01])).toBe(true);
    expect(ciExcludesZero([-0.1, 0.2])).toBe(false);
    expect(ciExcludesZero([0, 0.2])).toBe(false);
    expect(ciExcludesZero(null)).toBe(false);
  });

  it('computes Wilson intervals matching the fixture', () => {
    const [lo, hi] = wilsonCI(18, 20);
    expect(lo).toBeCloseTo(0.699, 3);
    expect(hi).toBeCloseTo(0.9721, 3);
    expect(wilsonCI(0, 0)).toEqual([0, 1]);
    const [l2, h2] = wilsonCI(0, 5);
    expect(l2).toBe(0);
    expect(h2).toBeGreaterThan(0);
  });
});

describe('sorting', () => {
  it('sorts runs by a numeric key with nulls last in both directions, stably', () => {
    const rs = [run('a', { cost_usd: 2 }), run('b', { cost_usd: null }), run('c', { cost_usd: 1 }), run('d', { cost_usd: 2 })];
    expect(sortRuns(rs, 'cost_usd', 'asc').map((r) => r.run_id)).toEqual(['c', 'a', 'd', 'b']);
    expect(sortRuns(rs, 'cost_usd', 'desc').map((r) => r.run_id)).toEqual(['a', 'd', 'c', 'b']);
    expect(sortRuns(rs, 'agent', 'asc').map((r) => r.run_id)).toEqual(['a', 'b', 'c', 'd']);
    // input not mutated
    expect(rs.map((r) => r.run_id)).toEqual(['a', 'b', 'c', 'd']);
  });
});

describe('categories', () => {
  it('lists categories sorted and unique', () => {
    expect(categories(tiny)).toEqual(['bugfix', 'function']);
    expect(categories(fixture)).toEqual(['bugfix', 'feature', 'function']);
  });

  it('aggregates per-category pass rates from results', () => {
    const agg = aggregateByCategory(tiny.results, tasks, 'r1');
    expect(agg.bugfix.n).toBe(1);
    expect(agg.bugfix.pass_rate).toBe(1);
    expect(agg.function.n).toBe(2);
    expect(agg.function.pass_rate).toBe(0.5);
    expect(agg.function.ci[0]).toBeLessThan(0.5);
  });

  it('categoryStats prefers by_category and falls back to computed values', () => {
    const data = { ...tiny, runs: [run('r1', { by_category: { bugfix: { n: 9, pass_rate: 0.1, ci: [0, 0.4] } } }), run('r2')] };
    const s = categoryStats(data);
    expect(s.bugfix.r1?.n).toBe(9); // from by_category
    expect(s.function.r1?.pass_rate).toBe(0.5); // computed
    expect(s.function.r2?.n).toBe(1); // r2 only has function/b
  });

  it('fixture by_category agrees with raw results', () => {
    for (const r of fixture.runs) {
      const agg = aggregateByCategory(fixture.results, fixture.tasks, r.run_id);
      for (const [c, stat] of Object.entries(r.by_category)) {
        expect(agg[c].n).toBe(stat.n);
        expect(agg[c].pass_rate).toBeCloseTo(stat.pass_rate, 3);
      }
    }
  });
});

describe('matrix', () => {
  it('classifies cells as pass / fail / partial / missing', () => {
    expect(cellStatus(res('r', 't', true))).toBe('pass');
    expect(cellStatus(res('r', 't', false, 0, 4))).toBe('fail');
    expect(cellStatus(res('r', 't', false, 2, 4))).toBe('partial');
    expect(cellStatus(null)).toBe('missing');
  });

  it('detects disagreement ignoring missing results', () => {
    expect(runsDisagree([res('a', 't', true), res('b', 't', false)])).toBe(true);
    expect(runsDisagree([res('a', 't', true), res('b', 't', true)])).toBe(false);
    expect(runsDisagree([res('a', 't', false), null])).toBe(false);
    expect(runsDisagree([])).toBe(false);
  });

  it('builds a task x run matrix with category and disagreement filters', () => {
    const all = buildMatrix(tiny);
    expect(all.map((r) => r.task.task_id)).toEqual(['bugfix/a', 'function/b', 'function/c']);
    expect(all[1].cells.map((c) => c.status)).toEqual(['pass', 'partial']);
    expect(all[2].cells.map((c) => c.status)).toEqual(['fail', 'missing']);
    expect(buildMatrix(tiny, { category: 'function' })).toHaveLength(2);
    expect(buildMatrix(tiny, { category: 'all' })).toHaveLength(3);
    const dis = buildMatrix(tiny, { onlyDisagree: true });
    expect(dis.map((r) => r.task.task_id)).toEqual(['function/b']);
    expect(buildMatrix(tiny, { category: 'bugfix', onlyDisagree: true })).toHaveLength(0);
  });

  it('builds a tooltip with hidden test counts and kill reason', () => {
    const r = { ...res('r1', 'bugfix/a', false, 1, 4), killed_by: 'timeout', wall_ms: 300000 };
    const tip = cellTooltip(tasks[0], tiny.runs[0], r);
    expect(tip).toContain('hidden tests 1/4');
    expect(tip).toContain('killed by: timeout');
    expect(tip).toContain('5m 00s');
    expect(cellTooltip(tasks[0], undefined, null)).toContain('no result');
  });

  it('fixture matrix covers every task and run', () => {
    const m = buildMatrix(fixture);
    expect(m).toHaveLength(fixture.tasks.length);
    expect(m.every((row) => row.cells.length === fixture.runs.length)).toBe(true);
    expect(buildMatrix(fixture, { onlyDisagree: true }).length).toBeGreaterThan(0);
  });
});

describe('colours & comparisons', () => {
  it('chooses colours for statuses, runs and pass rates', () => {
    expect(statusColor('pass')).not.toBe(statusColor('fail'));
    expect(runColor(0)).toBe(runColor(8));
    expect(runColor(-1)).toBe(runColor(7));
    expect(passRateColor(0.9)).toBe(statusColor('pass'));
    expect(passRateColor(0.6)).toBe(statusColor('partial'));
    expect(passRateColor(0.2)).toBe(statusColor('fail'));
    expect(passRateColor(null)).toBe(statusColor('missing'));
  });

  it('filters significant comparisons', () => {
    const sig = significantComparisons(fixture.comparisons);
    expect(sig.length).toBeGreaterThanOrEqual(1);
    expect(sig.every((c) => ciExcludesZero(c.ci))).toBe(true);
  });
});

describe('normalizeData', () => {
  it('fills defaults for missing optional fields', () => {
    const d = normalizeData({ runs: [{ ...run('x'), by_category: undefined as never, cost_usd: undefined as never }] });
    expect(d.title).toBeTruthy();
    expect(d.sample).toBe(false);
    expect(d.gate).toBeNull();
    expect(d.runs[0].by_category).toEqual({});
    expect(d.runs[0].cost_usd).toBeNull();
    expect(d.tasks).toEqual([]);
  });
});
