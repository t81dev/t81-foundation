# T81 Capability Contract & Governance

**Last Updated:** 2026-12-30 (`v4.1.0`)

## Capability Contract

The T81 Foundation is an experimental computing architecture and systems research platform committed to evidence-bounded determinism, fail-closed policy enforcement, and explicit contract boundaries. This document summarizes the guarantees provided to users and developers.

### 1. Determinism
Determinism guarantees are scoped to verified surfaces defined by governance artifacts (especially [`DETERMINISM_SURFACE_REGISTRY.md`](DETERMINISM_SURFACE_REGISTRY.md) and CI repro gates). Determinism is not globally guaranteed for all runtime paths or all hardware/libc combinations.

### 2. Stability
*   **TISC ISA:** Frozen at `TISC v1.9.0` (209 opcodes; `0–173` frozen core). Breaking changes require a major version bump and governance review.
*   **Public APIs:** Semantically versioned and locked under [`PUBLIC_API_LOCK.json`](PUBLIC_API_LOCK.json) (`4.1.0`) and [`SUBSTRATE_CONTRACTS.json`](SUBSTRATE_CONTRACTS.json) (`4.1.0`). Deprecation warnings are provided one minor cycle in advance.

### 3. Security
Capability-based runtime controls are enforced by Axion within process-level software boundaries. T81 does not currently provide hardware isolation or OS-level sandboxing as part of the core runtime guarantee.

### 4. Contract Authority
The authoritative implementation-bound capability statement is:

* `docs/reference/CAPABILITY_CONTRACT.md`

If this governance summary conflicts with the reference capability contract, the reference capability contract governs.

## Governance Model

The project is governed by a meritocratic process.

### Roles
*   **Maintainers**: Review and merge PRs, steer technical direction.
*   **Contributors**: Submit PRs, report issues.
*   **Users**: Provide feedback.

### Decision Making
Technical decisions are made through the RFC (Request for Comments) process.
