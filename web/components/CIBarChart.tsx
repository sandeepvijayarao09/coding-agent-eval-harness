import type { CI } from '@/lib/types';
import { formatCI } from '@/lib/data';

export interface Bar {
  key: string;
  label: string;
  value: number | null;
  ci: CI | null;
  color: string;
  n?: number;
}

export interface BarGroup {
  key: string;
  label: string;
  bars: Bar[];
}

interface Props {
  groups: BarGroup[];
  title: string;
  height?: number;
  /** Show per-bar labels under each bar (used when each group has one bar). */
  barLabels?: boolean;
}

/** Vertical bar chart (0..100%) with 95% CI whiskers, drawn as plain SVG. */
export function CIBarChart({ groups, title, height = 260, barLabels = false }: Props) {
  const barW = barLabels ? 56 : 34;
  const barGap = 6;
  const groupGap = barLabels ? 76 : 28;
  const m = { top: 16, right: 40, bottom: barLabels ? 56 : 44, left: 60 };
  const groupWidths = groups.map((g) => g.bars.length * barW + Math.max(0, g.bars.length - 1) * barGap);
  const innerW = groupWidths.reduce((a, b) => a + b, 0) + Math.max(0, groups.length - 1) * groupGap;
  const width = m.left + innerW + m.right;
  const innerH = height - m.top - m.bottom;
  const y = (v: number) => m.top + innerH * (1 - Math.max(0, Math.min(1, v)));
  const ticks = [0, 0.25, 0.5, 0.75, 1];

  let x0 = m.left;
  return (
    <svg
      className="chart"
      viewBox={`0 0 ${width} ${height}`}
      style={{ width: '100%', height: 'auto', maxWidth: width }}
      role="img"
      aria-label={title}
    >
      <title>{title}</title>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} className="grid" />
          <text x={m.left - 6} y={y(t)} className="axis" textAnchor="end" dominantBaseline="middle">
            {Math.round(t * 100)}%
          </text>
        </g>
      ))}
      {groups.map((g, gi) => {
        const gx = x0;
        x0 += groupWidths[gi] + groupGap;
        return (
          <g key={g.key}>
            {g.bars.map((b, bi) => {
              const bx = gx + bi * (barW + barGap);
              const cx = bx + barW / 2;
              const v = b.value ?? 0;
              return (
                <g key={b.key}>
                  <title>{`${g.label} — ${b.label}: ${formatCI(b.value, b.ci)}${b.n !== undefined ? ` (n=${b.n})` : ''}`}</title>
                  {b.value === null ? (
                    <text x={cx} y={y(0) - 4} className="axis" textAnchor="middle">
                      n/a
                    </text>
                  ) : (
                    <rect x={bx} y={y(v)} width={barW} height={y(0) - y(v)} fill={b.color} rx={2} />
                  )}
                  {b.ci && b.value !== null && (
                    <g className="whisker">
                      <line x1={cx} x2={cx} y1={y(b.ci[0])} y2={y(b.ci[1])} />
                      <line x1={cx - 7} x2={cx + 7} y1={y(b.ci[0])} y2={y(b.ci[0])} />
                      <line x1={cx - 7} x2={cx + 7} y1={y(b.ci[1])} y2={y(b.ci[1])} />
                    </g>
                  )}
                  {b.value !== null && (
                    <text x={cx} y={y(b.ci ? Math.max(b.ci[1], v) : v) - 5} className="value" textAnchor="middle">
                      {Math.round(v * 100)}
                    </text>
                  )}
                  {barLabels && (
                    <text x={cx} y={y(0) + 16} className="axis" textAnchor="middle">
                      {b.label.split(' · ').map((part, li) => (
                        <tspan key={li} x={cx} dy={li === 0 ? 0 : 14}>
                          {part.length > 24 ? `${part.slice(0, 23)}…` : part}
                        </tspan>
                      ))}
                    </text>
                  )}
                </g>
              );
            })}
            {!barLabels && (
              <text x={gx + groupWidths[gi] / 2} y={y(0) + 18} className="axis group-label" textAnchor="middle">
                {g.label}
              </text>
            )}
          </g>
        );
      })}
      <line x1={m.left} x2={width - m.right} y1={y(0)} y2={y(0)} className="baseline" />
    </svg>
  );
}

export function Legend({ items }: { items: { key: string; label: string; color: string }[] }) {
  return (
    <ul className="legend">
      {items.map((i) => (
        <li key={i.key}>
          <span className="swatch" style={{ background: i.color }} />
          {i.label}
        </li>
      ))}
    </ul>
  );
}
