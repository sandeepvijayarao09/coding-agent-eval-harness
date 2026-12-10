import fs from 'node:fs';
import path from 'node:path';
import { normalizeData } from './data';
import type { RunsData } from './types';

/** Build-time loader: $RUNS_JSON > public/data/runs.json > fixtures/sample-runs.json. */
export function loadRunsData(): { data: RunsData; source: string } {
  const root = process.cwd();
  const candidates = [
    process.env.RUNS_JSON ? path.resolve(root, process.env.RUNS_JSON) : null,
    path.join(root, 'public', 'data', 'runs.json'),
    path.join(root, 'fixtures', 'sample-runs.json'),
  ].filter((p): p is string => !!p);
  for (const p of candidates) {
    if (fs.existsSync(p)) {
      const raw = JSON.parse(fs.readFileSync(p, 'utf8'));
      return { data: normalizeData(raw), source: path.relative(root, p) || p };
    }
  }
  throw new Error(`No runs data found; tried: ${candidates.join(', ')}`);
}
