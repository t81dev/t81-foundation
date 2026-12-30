# T81 Architecture Visualization Data Foundation (v4.0.0)

**Document ID:** `T81-ARCH-VIZ-002-REPORT-R2`
**Release:** `v4.0.0`
**Baseline Commit:** `24742f65f0d1086cea037337e4a5e4b6f55cd72b` (2026-12-29)

The original `T81-ARCH-VIZ-002` report and its datasets are preserved in [`history/2026-11-30/`](history/2026-11-30/ARCHITECTURE_VISUALIZATION_REPORT.md).

## 1. Summary

The datasets in this directory describe the v4.0.0 architecture as a graph of components, relationships, interfaces, execution pathways, and evidence. `scripts/architecture/refresh_architecture_visualization.py` builds them from the archived snapshot: it moves source paths to the current layout, relocates line anchors by matching source text between `fc1c8800b` and `24742f65f`, and adds the v4.0.0 components.

| Dataset | Contents |
| :--- | :--- |
| `architecture_layers.json` | 7 layers |
| `architecture_nodes.json` | 46 components |
| `architecture_edges.json` | 58 relationships with source anchors |
| `architecture_interfaces.json` | 10 interface contracts |
| `execution_paths.json` | 13 statically traced pathways |
| `architecture_gaps.json` | 8 gaps |
| `component_evidence_index.json` | 9 `VERIFIED`, 32 `STATICALLY_SUPPORTED`, 3 `UNVERIFIED`, 2 `NOT_MAPPED` |
| `coverage_manifest.json` | 10 of 16 top-level directories represented (62.5%) |
| `research_programs.json` | 8 programs and the H01–H08 mappings |
| `pull_requests_snapshot.json` | 16 pull requests observed on 2026-12-29 |

## 2. Components Added for v4.0.0

- **Language and Development:** Native C++ MCP control plane, receipt CLI commands, and the Python SDK (`t81==4.0.0`).
- **Instruction and Execution:** Dual-Rail TMatMul with the SBDR1T2D cache, and the staged regime dispatch selector.
- **System Services:** Ed25519 receipt sealing and DAG verification, and provider governance.
- **Operating-System Architecture:** DEC-004 Horizon D Plane 2, recorded as a planned design target.
- **Research and Assurance:** v4.0.0 substrate contracts, the ternary substrate conformance kit, and the Research Commons.

## 3. Evidence Boundaries

- `VERIFIED` remains limited to the components with SCG-07 or CPA-004 qualification receipts. New components are `STATICALLY_SUPPORTED` or `NOT_MAPPED`.
- `PRODUCTION_CORE` means an implemented, test-covered subsystem in this repository. It is not a production-readiness claim.
- Execution pathways are statically traced. The `01_bigint_add.trace` evidence keeps its original pinned baseline.
- CMake test targets are derived from the `CMakeLists.txt` files at the baseline commit.
- Directory representation counts top-level directories cited by at least one component. It is not a measure of code coverage or project completion.

## 4. Validation

```bash
python3 scripts/architecture/refresh_architecture_visualization.py --check
python3 scripts/ci/validate_architecture_visualization.py --drift-check
```

See [`DASHBOARD_GUIDE.md`](DASHBOARD_GUIDE.md) for launch and navigation instructions.
