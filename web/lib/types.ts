export type CI = [number, number];

export interface CategoryStat {
  n: number;
  pass_rate: number;
  ci: CI;
}

export interface Run {
  run_id: string;
  agent: string;
  model: string;
  created: string;
  n_tasks: number;
  pass_rate: number;
  ci: CI;
  by_category: Record<string, CategoryStat>;
  tasks_per_hour: number | null;
  cost_usd: number | null;
  wall_s: number | null;
}

export interface Task {
  task_id: string;
  category: string;
  difficulty: string | null;
  title: string | null;
}

export interface Result {
  run_id: string;
  task_id: string;
  passed: boolean;
  hidden_passed: number;
  hidden_total: number;
  wall_ms: number | null;
  killed_by: string | null;
  cost_usd: number | null;
}

export interface Comparison {
  a: string;
  b: string;
  diff: number;
  ci: CI;
  p_value: number | null;
  n_tasks: number;
  a_only: number;
  b_only: number;
}

export interface Gate {
  baseline: string;
  candidate: string;
  drop: number;
  ci: CI;
  max_drop: number;
  status: 'pass' | 'fail';
  reason: string;
}

export interface RunsData {
  generated: string;
  title: string;
  sample: boolean;
  runs: Run[];
  tasks: Task[];
  results: Result[];
  comparisons: Comparison[];
  gate: Gate | null;
}

export type CellStatus = 'pass' | 'fail' | 'partial' | 'missing';

export interface MatrixCell {
  run_id: string;
  status: CellStatus;
  result: Result | null;
}

export interface MatrixRow {
  task: Task;
  cells: MatrixCell[];
  disagree: boolean;
}

export type SortKey =
  | 'agent'
  | 'model'
  | 'n_tasks'
  | 'pass_rate'
  | 'tasks_per_hour'
  | 'cost_usd'
  | 'wall_s'
  | 'created';
