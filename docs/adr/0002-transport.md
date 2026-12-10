# ADR 0002: One `limactl shell` process per grading job (no executor daemon yet)

Status: accepted, 2026-12-09

## Context
The harness runs on macOS and the sandbox runs in a Linux VM. Each grading job has to cross that boundary.

## Options
1. `limactl shell <vm> -- sudo cellblock run ...` per job, payload on stdin. Lima reuses an SSH
   ControlMaster connection.
2. A long-running executor service in the VM (HTTP/gRPC) that receives payloads and runs cellblock.
3. Run the whole harness inside the VM.

## Decision
Option 1. Measured transport overhead is ~40 ms per call (`limactl shell cellblock -- true`), and a full
grading job, including cellblock setup and Python start-up, takes ~70 ms for a repo task. Model calls take
seconds, so transport is not the bottleneck for agent runs. Option 2 adds a network service that has to be
secured and kept alive. Option 3 would put the `claude` CLI login inside the VM.

## Consequences
- The executor is a plain argv prefix, so the same code runs on a Linux CI runner with prefix `sudo` (no VM).
- When re-grading cached runs (no model calls), transport is a visible share of the time. A daemon with a
  warm pool is the first optimisation if grading throughput matters.
