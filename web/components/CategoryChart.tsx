'use client';

import { useState } from 'react';
import type { CategoryStat, Run } from '@/lib/types';
import { formatCI, runColor, runLabel } from '@/lib/data';
import { CIBarChart, Legend, type BarGroup } from './CIBarChart';

interface Props {
  runs: Run[];
  categories: string[];
  stats: Record<string, Record<string, CategoryStat | null>>;
}

/** Grouped per-category chart; selector switches between all categories and a single one. */
export function CategoryChart({ runs, categories, stats }: Props) {
  const [cat, setCat] = useState<string>('all');
  const shown = cat === 'all' ? categories : [cat];
  const groups: BarGroup[] = shown.map((c) => ({
    key: c,
    label: c,
    bars: runs.map((r, i) => {
      const s = stats[c]?.[r.run_id] ?? null;
      return {
        key: r.run_id,
        label: runLabel(r),
        value: s ? s.pass_rate : null,
        ci: s ? s.ci : null,
        color: runColor(i),
        n: s?.n,
      };
    }),
  }));

  return (
    <div>
      <div className="controls">
        <label>
          Category{' '}
          <select value={cat} onChange={(e) => setCat(e.target.value)}>
            <option value="all">all (grouped)</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Legend items={runs.map((r, i) => ({ key: r.run_id, label: runLabel(r), color: runColor(i) }))} />
      <div className="chart-scroll">
        <CIBarChart groups={groups} title={`Pass rate by category (${cat})`} />
      </div>
      {cat !== 'all' && (
        <table className="compact">
          <thead>
            <tr>
              <th>Run</th>
              <th>n</th>
              <th>Pass rate [95% CI]</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => {
              const s = stats[cat]?.[r.run_id];
              return (
                <tr key={r.run_id}>
                  <td>{runLabel(r)}</td>
                  <td className="num">{s?.n ?? '—'}</td>
                  <td className="num">{s ? formatCI(s.pass_rate, s.ci) : '—'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
