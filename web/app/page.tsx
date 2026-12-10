import type { Comparison, Gate, RunsData } from '@/lib/types';
import {
  categories as listCategories,
  categoryStats,
  ciExcludesZero,
  formatDate,
  formatDiff,
  formatPValue,
  formatPct,
  runById,
  runColor,
  runLabel,
} from '@/lib/data';
import { loadRunsData } from '@/lib/load';
import { CIBarChart } from '@/components/CIBarChart';
import { CategoryChart } from '@/components/CategoryChart';
import { RunsTable } from '@/components/RunsTable';
import { TaskMatrix } from '@/components/TaskMatrix';

function name(data: RunsData, id: string): string {
  const r = runById(data, id);
  return r ? runLabel(r) : id;
}

function ComparisonsTable({ data, comparisons }: { data: RunsData; comparisons: Comparison[] }) {
  if (comparisons.length === 0) return <p className="muted">No pairwise comparisons in this export.</p>;
  return (
    <div className="table-scroll">
      <table className="data">
        <thead>
          <tr>
            <th>A</th>
            <th>B</th>
            <th className="num">Diff A−B [95% CI]</th>
            <th className="num">p-value</th>
            <th className="num">A only</th>
            <th className="num">B only</th>
            <th className="num">Tasks</th>
          </tr>
        </thead>
        <tbody>
          {comparisons.map((c) => {
            const sig = ciExcludesZero(c.ci);
            return (
              <tr
                key={`${c.a}|${c.b}`}
                className={sig ? (c.diff > 0 ? 'sig sig-pos' : 'sig sig-neg') : undefined}
                title={sig ? 'CI excludes 0' : 'CI includes 0'}
              >
                <td>{name(data, c.a)}</td>
                <td>{name(data, c.b)}</td>
                <td className="num">
                  {formatDiff(c.diff, c.ci)}
                  {sig && <span className="badge">significant</span>}
                </td>
                <td className="num">{formatPValue(c.p_value)}</td>
                <td className="num">{c.a_only}</td>
                <td className="num">{c.b_only}</td>
                <td className="num">{c.n_tasks}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="muted small">
        Highlighted rows have a 95% CI that excludes 0. “A only” / “B only” are discordant tasks solved by just one
        run.
      </p>
    </div>
  );
}

function GateCard({ data, gate }: { data: RunsData; gate: Gate | null }) {
  if (!gate) {
    return (
      <div className="card gate gate-none">
        <h3>Regression gate</h3>
        <p className="muted">No gate configured for this export.</p>
      </div>
    );
  }
  const pass = gate.status === 'pass';
  return (
    <div className={`card gate ${pass ? 'gate-pass' : 'gate-fail'}`} id="gate">
      <div className="gate-head">
        <h3>Regression gate</h3>
        <span className={`status ${pass ? 'ok' : 'bad'}`}>{pass ? 'PASS' : 'FAIL'}</span>
      </div>
      <dl>
        <dt>Baseline</dt>
        <dd>{name(data, gate.baseline)}</dd>
        <dt>Candidate</dt>
        <dd>{name(data, gate.candidate)}</dd>
        <dt>Drop (baseline − candidate)</dt>
        <dd>{formatDiff(gate.drop, gate.ci)}</dd>
        <dt>Max allowed drop</dt>
        <dd>{formatPct(gate.max_drop)}</dd>
      </dl>
      <p className="reason">{gate.reason}</p>
    </div>
  );
}

export default function Page() {
  const { data, source } = loadRunsData();
  const cats = listCategories(data);
  const stats = categoryStats(data);

  return (
    <main>
      <header className="page-header">
        <h1>{data.title}</h1>
        <p className="muted">
          Generated {formatDate(data.generated)} · {data.runs.length} runs · {data.tasks.length} tasks · source{' '}
          <code>{source}</code>
        </p>
        {data.sample && (
          <div className="banner" role="note">
            <strong>Sample data.</strong> These numbers come from a fake fixture, not a real eval run. Export real
            results to <code>public/data/runs.json</code> and rebuild.
          </div>
        )}
      </header>

      <section>
        <h2>Runs</h2>
        <RunsTable runs={data.runs} />
      </section>

      <section className="grid-2">
        <div>
          <h2>Pass rate per run</h2>
          <div className="chart-scroll">
            <CIBarChart
              title="Overall pass rate per run with 95% CI"
              barLabels
              groups={data.runs.map((r, i) => ({
                key: r.run_id,
                label: runLabel(r),
                bars: [
                  {
                    key: r.run_id,
                    label: runLabel(r),
                    value: r.pass_rate,
                    ci: r.ci,
                    color: runColor(i),
                    n: r.n_tasks,
                  },
                ],
              }))}
            />
          </div>
        </div>
        <div>
          <h2>Pass rate by category</h2>
          <CategoryChart runs={data.runs} categories={cats} stats={stats} />
        </div>
      </section>

      <section>
        <h2>Pairwise comparisons</h2>
        <ComparisonsTable data={data} comparisons={data.comparisons} />
      </section>

      <section>
        <h2>Gate</h2>
        <GateCard data={data} gate={data.gate} />
      </section>

      <section>
        <h2>Task × run matrix</h2>
        <TaskMatrix data={data} categories={cats} />
      </section>

      <footer className="muted small">coding-agent-eval-harness dashboard · static export</footer>
    </main>
  );
}
