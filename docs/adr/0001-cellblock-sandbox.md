# ADR 0001: Grade inside cellblock, not Docker or a plain subprocess

Status: accepted, 2026-12-09

## Context
Candidate patches are untrusted code. The grader must run thousands of them per hour, each in a fresh
environment, on a laptop (Apple M5 Pro) with no Linux kernel of its own.

## Decision
Run every grading job as `cellblock run` (7 namespaces, pivot_root into a read-only Python rootfs, all
capabilities dropped, no_new_privs, cgroups v2 memory/CPU/PID limits, seccomp allowlist) inside a Lima VM.
The rootfs is built by `scripts/build-py-rootfs.sh`: busybox, the VM's CPython 3.12 with its stdlib and
shared libraries, 49 MB. Limits per run: 256 MB memory, 32 PIDs, 1 CPU, 64 MB scratch tmpfs, no network.

## Consequences
- Measured: cellblock contains 6/6 escape probes that all succeed through the unsandboxed local executor
  (results/isolation-*.json).
- Python needs nothing beyond cellblock's allowlist, except `setitimer`, which is denied. Per-call timeouts
  inside function tasks are therefore unavailable (whole-child timeout still applies).
- Accepted risk: shared kernel. Firecracker would be a separate backend behind the same `Executor` interface.
- A `LocalExecutor` stays for unit tests and task authoring. It is never the default.
