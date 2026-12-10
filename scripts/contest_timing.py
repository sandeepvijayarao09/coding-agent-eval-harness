import asyncio, json, secrets, sys
sys.path.insert(0, "src")
from ceh.tasks import load_suite
from ceh.sandbox import make_executor
from pathlib import Path

async def main():
    ex = make_executor("lima")
    tasks = load_suite(Path("tasks"), categories=["contest"])
    runs = {k: {a["task_id"]: a for a in json.load(open(f"results/runs/{k}.json"))["attempts"]} for k in ["haiku", "haiku-sample2", "haiku-repair1", "sonnet", "sonnet-repair1"]}
    for t in tasks:
        inputs = [io["args"] for io in t.visible_io] + t.hidden_inputs
        r = await ex.run({"mode": "stdio", "nonce": secrets.token_hex(8), "files": {"solution.py": t.reference}, "inputs": inputs, "per_test_s": 30}, timeout_s=600)
        ms = [x["ms"] for x in r.result["runs"]]
        line = f"{t.id:<12} ref max {max(ms):7.0f} ms"
        if max(ms) > 1000:
            # model candidates timing on this task
            for k, rr in runs.items():
                cand = rr[t.id]["candidate"]["solution.py"]
                r2 = await ex.run({"mode": "stdio", "nonce": "x", "files": {"solution.py": cand}, "inputs": inputs, "per_test_s": 30}, timeout_s=900)
                m2 = [x["ms"] for x in r2.result["runs"]]
                line += f" | {k} max {max(m2):.0f}"
        print(line, flush=True)
asyncio.run(main())
