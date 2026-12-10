"""Check that a (replayed) run reproduces the verdicts of a reference run on the tasks it covers."""
import json
import sys

ref = {a["task_id"]: a for a in json.load(open(sys.argv[1]))["attempts"]}
new = json.load(open(sys.argv[2]))["attempts"]
bad = [a["task_id"] for a in new
       if (a["passed"], a["hidden_passed"]) != (ref[a["task_id"]]["passed"], ref[a["task_id"]]["hidden_passed"])]
for a in new:
    print(f"  {a['task_id']:<24} {'PASS' if a['passed'] else 'fail'} hidden {a['hidden_passed']}/{a['hidden_total']}")
print(f"{len(new) - len(bad)}/{len(new)} verdicts match the committed run" + (f"; mismatches: {bad}" if bad else ""))
sys.exit(1 if bad else 0)
