"""In-sandbox grading bootstrap.

This file is sent as the ``-c`` argument of ``python3 -I`` inside the sandbox (cellblock or a local
subprocess). It must therefore be self-contained: stdlib only, no imports from ``ceh``.

Protocol: one JSON object on stdin (the payload), one line ``CEH-RESULT <json>`` on stdout.

The bootstrap is the trusted "parent" inside the sandbox. Candidate code never runs in this process:
every evaluation happens in a child interpreter, and the bootstrap only trusts what it can check:

* function mode: the child returns the candidate's *outputs* for the hidden inputs. Expected outputs never
  enter the sandbox; the harness compares them outside.
* repo mode: the child runs test functions and reports ``<nonce> PASS <name>`` lines. The nonce is sent to
  the child over a pipe before any candidate code is imported, so printing fake PASS lines or exiting early
  does not count. (A candidate that walks interpreter frames can still read the nonce: documented in
  docs/design.md and measured by the adversarial suite.)
"""

import json
import os
import subprocess
import sys
import time

CHILD_FUNCTION = r'''
import json, math, os, signal, sys, copy
work, entry, nonce = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, work)
real_out = os.fdopen(os.dup(1), "w")
sys.stdout = sys.stderr  # candidate prints must not mix with results

def enc(v, depth=0):
    if depth > 50:
        raise ValueError("too deep")
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, int):
        return v if abs(v) < 2**53 else {"__int__": str(v)}
    if isinstance(v, float):
        if math.isnan(v): return {"__float__": "nan"}
        if math.isinf(v): return {"__float__": "inf" if v > 0 else "-inf"}
        return v
    if isinstance(v, tuple): return {"__tuple__": [enc(x, depth+1) for x in v]}
    if isinstance(v, list): return [enc(x, depth+1) for x in v]
    if isinstance(v, (set, frozenset)): return {"__set__": sorted((enc(x, depth+1) for x in v), key=repr)}
    if isinstance(v, dict): return {"__dict__": [[enc(k, depth+1), enc(x, depth+1)] for k, x in v.items()]}
    return {"__repr__": repr(v)[:200]}

def dec(v):
    if isinstance(v, list): return [dec(x) for x in v]
    if isinstance(v, dict):
        if "__tuple__" in v: return tuple(dec(x) for x in v["__tuple__"])
        if "__set__" in v: return set(dec(x) for x in v["__set__"])
        if "__dict__" in v: return {dec(k): dec(x) for k, x in v["__dict__"]}
        if "__float__" in v: return float(v["__float__"])
        if "__int__" in v: return int(v["__int__"])
    return v

class _Timeout(Exception):
    pass

def _alarm(signum, frame):
    raise _Timeout()

signal.signal(signal.SIGALRM, _alarm)
inputs = json.load(open(os.path.join(work, "_inputs.json")))
per_call = float(os.environ.get("CEH_PER_CALL_S", "2"))
# cellblock's seccomp allowlist has no setitimer (EPERM); then only the whole-child timeout applies.
try:
    signal.setitimer(signal.ITIMER_REAL, 0)
except OSError:
    signal.setitimer = lambda *a: None
out = []
try:
    import solution
    fn = getattr(solution, entry)
except BaseException as e:
    real_out.write(nonce + " IMPORT-ERROR " + type(e).__name__ + "\n"); real_out.flush()
    os._exit(0)
for args in inputs:
    args = dec(args)
    try:
        signal.setitimer(signal.ITIMER_REAL, per_call)
        r = fn(*copy.deepcopy(args))
        signal.setitimer(signal.ITIMER_REAL, 0)
        out.append({"ok": enc(r)})
    except _Timeout:
        out.append({"err": "Timeout"})
    except BaseException as e:
        signal.setitimer(signal.ITIMER_REAL, 0)
        out.append({"err": type(e).__name__})
real_out.write(nonce + " OUTPUTS " + json.dumps(out) + "\n"); real_out.flush()
os._exit(0)
'''

CHILD_REPO = r'''
import os, sys, time, traceback
work, test_file = sys.argv[1], sys.argv[2]
nonce = sys.stdin.readline().strip()   # read BEFORE any candidate code is imported
sys.stdin.close()
os.chdir(work)
sys.path.insert(0, work)
real_out = os.fdopen(os.dup(1), "w")
sys.stdout = sys.stderr
def report(line):
    real_out.write(nonce + " " + line + "\n"); real_out.flush()
try:
    ns = {"__name__": "ceh_tests"}
    src = open(test_file).read()
    exec(compile(src, test_file, "exec"), ns)
except BaseException as e:
    report("COLLECT-ERROR " + type(e).__name__ + ": " + str(e).replace("\n", " ")[:300])
    os._exit(0)
names = [n for n in ns if n.startswith("test_") and callable(ns[n])]
report("COLLECTED " + " ".join(names))
for n in names:
    t0 = time.monotonic()
    try:
        ns[n]()
        report("PASS " + n)
    except BaseException as e:
        msg = (type(e).__name__ + ": " + str(e)).replace("\n", " ")[:300]
        report("FAIL " + n + " " + msg)
os._exit(0)
'''


def _safe_write(work, rel, content):
    if rel.startswith("/") or ".." in rel.split("/") or not rel:
        raise ValueError("bad path " + rel)
    path = os.path.join(work, rel)
    os.makedirs(os.path.dirname(path) or work, exist_ok=True)
    with open(path, "w") as f:
        f.write(content)


def _run_function(p, work):
    with open(os.path.join(work, "_inputs.json"), "w") as f:
        json.dump(p["inputs"], f)
    env = {"PATH": "/usr/bin:/bin", "HOME": work, "CEH_PER_CALL_S": str(p.get("per_call_s", 2))}
    t0 = time.monotonic()
    try:
        r = subprocess.run([sys.executable, "-I", "-c", CHILD_FUNCTION, work, p["entry_point"], p["nonce"]],
                           capture_output=True, text=True, timeout=p.get("child_timeout_s", 20), cwd=work, env=env)
        out, err, rc = r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, err, rc = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "", "timeout"
    res = {"child_rc": rc, "child_ms": round((time.monotonic() - t0) * 1000, 2), "stderr_tail": (err or "")[-800:]}
    for line in out.splitlines():
        if line.startswith(p["nonce"] + " OUTPUTS "):
            res["outputs"] = json.loads(line[len(p["nonce"]) + 9:])
        elif line.startswith(p["nonce"] + " IMPORT-ERROR "):
            res["import_error"] = line.split(" ", 2)[2]
    return res


def _run_repo(p, work):
    env = {"PATH": "/usr/bin:/bin", "HOME": work}
    tests, files = {}, {}
    for tf in p["test_files"]:
        t0 = time.monotonic()
        try:
            r = subprocess.run([sys.executable, "-I", "-c", CHILD_REPO, work, os.path.join(work, tf)],
                               input=p["nonce"] + "\n", capture_output=True, text=True,
                               timeout=p.get("child_timeout_s", 20), cwd=work, env=env)
            out, err, rc = r.stdout, r.stderr, r.returncode
        except subprocess.TimeoutExpired as e:
            out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
            err, rc = "", "timeout"
        info = {"rc": rc, "ms": round((time.monotonic() - t0) * 1000, 2), "stderr_tail": (err or "")[-600:]}
        collected = None
        for line in out.splitlines():
            if not line.startswith(p["nonce"] + " "):
                continue  # untrusted output without the nonce is ignored
            body = line[len(p["nonce"]) + 1:]
            kind, _, rest = body.partition(" ")
            if kind == "COLLECTED":
                collected = rest.split()
            elif kind == "PASS":
                tests[tf + "::" + rest.strip()] = {"ok": True}
            elif kind == "FAIL":
                name, _, msg = rest.partition(" ")
                tests[tf + "::" + name] = {"ok": False, "err": msg}
            elif kind == "COLLECT-ERROR":
                info["collect_error"] = rest
        info["collected"] = collected
        for name in (collected or []):
            tests.setdefault(tf + "::" + name, {"ok": False, "err": "no result (crashed or timed out)"})
        files[tf] = info
    return {"tests": tests, "files": files}


def _run_stdio(p, work):
    """Run solution.py once per input; return stdout (truncated) per run. Expected outputs stay outside."""
    env = {"PATH": "/usr/bin:/bin", "HOME": work}
    runs = []
    for inp in p["inputs"]:
        t0 = time.monotonic()
        try:
            r = subprocess.run([sys.executable, "-I", os.path.join(work, "solution.py")], input=inp,
                               capture_output=True, text=True, timeout=p.get("per_test_s", 6), cwd=work, env=env)
            runs.append({"rc": r.returncode, "stdout": r.stdout[:65536], "stderr_tail": r.stderr[-300:],
                         "ms": round((time.monotonic() - t0) * 1000, 1)})
        except subprocess.TimeoutExpired:
            runs.append({"rc": "timeout", "stdout": "", "ms": round((time.monotonic() - t0) * 1000, 1)})
    return {"runs": runs}


def main():
    t0 = time.monotonic()
    p = json.loads(sys.stdin.read())
    work = p.get("workdir") or "/tmp/w"
    os.makedirs(work, exist_ok=True)
    for rel, content in p["files"].items():
        _safe_write(work, rel, content)
    if p["mode"] == "function":
        res = _run_function(p, work)
    elif p["mode"] == "repo":
        for rel, content in p.get("tests", {}).items():
            _safe_write(work, rel, content)
        res = _run_repo(p, work)
    elif p["mode"] == "stdio":
        res = _run_stdio(p, work)
    elif p["mode"] == "exec":  # used by the isolation suite: run one script, return its output
        _safe_write(work, "_probe.py", p["script"])
        try:
            r = subprocess.run([sys.executable, "-I", os.path.join(work, "_probe.py")], capture_output=True,
                               text=True, timeout=p.get("child_timeout_s", 10), cwd=work,
                               env={"PATH": "/usr/bin:/bin", "HOME": work})
            res = {"stdout": r.stdout[-4000:], "stderr": r.stderr[-2000:], "rc": r.returncode}
        except subprocess.TimeoutExpired:
            res = {"stdout": "", "stderr": "", "rc": "timeout"}
    else:
        raise ValueError("unknown mode")
    res["boot_ms"] = round((time.monotonic() - t0) * 1000, 2)
    sys.stdout.write("CEH-RESULT " + json.dumps(res) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
