'use client';

import { useMemo, useState } from 'react';
import type { RunsData } from '@/lib/types';
import { buildMatrix, cellTooltip, runLabel, statusColor } from '@/lib/data';

interface Props {
  data: RunsData;
  categories: string[];
}

export function TaskMatrix({ data, categories }: Props) {
  const [category, setCategory] = useState('all');
  const [onlyDisagree, setOnlyDisagree] = useState(false);
  const rows = useMemo(() => buildMatrix(data, { category, onlyDisagree }), [data, category, onlyDisagree]);
  const runById = new Map(data.runs.map((r) => [r.run_id, r]));

  return (
    <div>
      <div className="controls">
        <label>
          Category{' '}
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="all">all</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
        <label>
          <input type="checkbox" checked={onlyDisagree} onChange={(e) => setOnlyDisagree(e.target.checked)} /> only
          tasks where runs disagree
        </label>
        <span className="muted">
          {rows.length} task{rows.length === 1 ? '' : 's'}
        </span>
      </div>
      <ul className="legend">
        {(['pass', 'partial', 'fail', 'missing'] as const).map((s) => (
          <li key={s}>
            <span className="swatch" style={{ background: statusColor(s) }} />
            {s === 'partial' ? 'fail (some hidden tests passed)' : s === 'missing' ? 'no result' : s}
          </li>
        ))}
      </ul>
      <div className="table-scroll">
        <table className="matrix">
          <thead>
            <tr>
              <th>Task</th>
              <th>Category</th>
              {data.runs.map((r) => (
                <th key={r.run_id} className="run-col" title={r.run_id}>
                  {runLabel(r)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.task.task_id} className={row.disagree ? 'disagree' : undefined}>
                <td title={row.task.title ?? undefined}>
                  <code>{row.task.task_id}</code>
                  {row.task.difficulty && <span className="tag">{row.task.difficulty}</span>}
                </td>
                <td>{row.task.category}</td>
                {row.cells.map((c) => (
                  <td key={c.run_id} className="cell-td">
                    <span
                      className="cell"
                      style={{ background: statusColor(c.status) }}
                      title={cellTooltip(row.task, runById.get(c.run_id), c.result)}
                    >
                      {c.result ? `${c.result.hidden_passed}/${c.result.hidden_total}` : '–'}
                      {c.result?.killed_by ? ' ⚠' : ''}
                    </span>
                  </td>
                ))}
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={2 + data.runs.length} className="muted">
                  No tasks match the current filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
