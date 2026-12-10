"""Results store (SQLite) and per-run JSON export."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SCHEMA = """
create table if not exists runs (
  run_id text primary key, agent text, created text, executor text, llm_mode text, n_tasks int,
  wall_s real, concurrency int, suite_digest text, notes text
);
create table if not exists attempts (
  run_id text, task_id text, task_digest text, category text, difficulty text,
  passed int, hidden_passed int, hidden_total int, visible_passed int, visible_total int,
  grade_ms real, solve_ms real, killed_by text, error text,
  model text, llm_calls int, cached_calls int, cost_usd real, llm_s real, repair_rounds int,
  patch text, candidate text, transcript text,
  primary key (run_id, task_id)
);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def add_run(self, **kw) -> None:
        kw = dict(kw, notes=json.dumps(kw.get("notes") or {}))
        cols = ",".join(kw)
        self.db.execute(f"insert or replace into runs ({cols}) values ({','.join('?' * len(kw))})", list(kw.values()))
        self.db.commit()

    def add_attempt(self, **kw) -> None:
        for k in ("candidate", "transcript"):
            if not isinstance(kw.get(k), str):
                kw[k] = json.dumps(kw.get(k))
        cols = ",".join(kw)
        self.db.execute(f"insert or replace into attempts ({cols}) values ({','.join('?' * len(kw))})",
                        list(kw.values()))
        self.db.commit()

    def run(self, run_id: str) -> dict:
        r = self.db.execute("select * from runs where run_id=?", (run_id,)).fetchone()
        if r is None:
            raise KeyError(run_id)
        d = dict(r)
        d["notes"] = json.loads(d["notes"] or "{}")
        return d

    def attempts(self, run_id: str) -> list[dict]:
        return [dict(r) for r in self.db.execute("select * from attempts where run_id=? order by task_id", (run_id,))]

    def runs(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("select * from runs order by created")]


def export_run(store: Store, run_id: str, out_dir: Path) -> Path:
    """Write results/runs/<run_id>.json: run metadata + every attempt (patch, candidate, transcript)."""
    run = store.run(run_id)
    atts = store.attempts(run_id)
    for a in atts:
        a["candidate"] = json.loads(a["candidate"] or "null")
        a["transcript"] = json.loads(a["transcript"] or "null")
        a["passed"] = bool(a["passed"])
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{run_id}.json"
    p.write_text(json.dumps({"run": run, "attempts": atts}, indent=1, sort_keys=True))
    return p


def load_run_file(p: Path) -> dict:
    return json.loads(p.read_text())
