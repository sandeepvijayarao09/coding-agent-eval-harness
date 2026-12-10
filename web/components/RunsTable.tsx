'use client';

import { useState } from 'react';
import type { Run, SortKey } from '@/lib/types';
import {
  formatCI,
  formatCost,
  formatDuration,
  formatNumber,
  passRateColor,
  runColor,
  sortRuns,
} from '@/lib/data';

const COLS: { key: SortKey; label: string; num?: boolean }[] = [
  { key: 'agent', label: 'Agent' },
  { key: 'model', label: 'Model' },
  { key: 'n_tasks', label: 'Tasks', num: true },
  { key: 'pass_rate', label: 'Pass rate [95% CI]', num: true },
  { key: 'tasks_per_hour', label: 'Tasks/hour', num: true },
  { key: 'cost_usd', label: 'Cost', num: true },
  { key: 'wall_s', label: 'Wall time', num: true },
];

export function RunsTable({ runs }: { runs: Run[] }) {
  const [sort, setSort] = useState<{ key: SortKey; dir: 'asc' | 'desc' }>({ key: 'pass_rate', dir: 'desc' });
  const colorIdx = new Map(runs.map((r, i) => [r.run_id, i]));
  const sorted = sortRuns(runs, sort.key, sort.dir);
  const click = (key: SortKey) =>
    setSort((s) => (s.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'desc' }));

  return (
    <div className="table-scroll">
      <table id="runs-table" className="data">
        <thead>
          <tr>
            {COLS.map((c) => (
              <th key={c.key} className={c.num ? 'num' : undefined}>
                <button type="button" className="sort" onClick={() => click(c.key)}>
                  {c.label}
                  {sort.key === c.key ? (sort.dir === 'asc' ? ' ▲' : ' ▼') : ''}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={r.run_id} title={r.run_id}>
              <td>
                <span className="swatch" style={{ background: runColor(colorIdx.get(r.run_id) ?? 0) }} />
                {r.run_id} <span className="muted">({r.agent})</span>
              </td>
              <td>{r.model}</td>
              <td className="num">{r.n_tasks}</td>
              <td className="num">
                <span className="dot" style={{ background: passRateColor(r.pass_rate) }} />
                {formatCI(r.pass_rate, r.ci)}
              </td>
              <td className="num">{formatNumber(r.tasks_per_hour, 1)}</td>
              <td className="num">{formatCost(r.cost_usd)}</td>
              <td className="num">{formatDuration(r.wall_s)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
