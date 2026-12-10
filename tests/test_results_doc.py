"""The determinism and throughput numbers quoted in README/RESULTS match results/throughput-regrade.jsonl."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _rows():
    return [json.loads(l) for l in (ROOT / "results/throughput-regrade.jsonl").read_text().splitlines() if l.strip()]


def test_regrade_count_and_mismatches_match_docs():
    rows = _rows()
    total = sum(r["gradings"] for r in rows)
    assert all(r["mismatches"] == 0 for r in rows)
    assert f"{total:,}" in " ".join((ROOT / "README.md").read_text().split())
    assert f"{total:,} re-gradings" in " ".join((ROOT / "RESULTS.md").read_text().split())


def test_throughput_rows_quoted_in_results():
    text = (ROOT / "RESULTS.md").read_text()
    for r in _rows():
        assert f"{r['gradings_per_hour']:,}" in text
