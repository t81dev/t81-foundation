# Release Policy

> **Source of Truth:** This document defines the **release process, artifact integrity, and signing policy**.

**Last Updated:** 2026-12-30 (`v4.1.0`)

## 1. Release Types

- **Substrate Releases (`vX.Y.Z`):** SemVer-compliant research-instrument releases (currently `v4.x`; see [`VERSIONING.md`](../../reference/VERSIONING.md)).
- **Release Candidates (`vX.Y.Z-rcN`):** Pre-release builds for final validation.
- **Nightly/Dev Builds:** Automated builds from `main`.

## 2. Artifact Integrity

Release pipelines verify and publish integrity metadata:

- **Reproducible Builds:** Release binaries follow the [Reproducibility Guide](../../reference/REPRODUCIBILITY.md) and cross-architecture determinism gates.
- **Checksums & SBOM:** Release tags (`v*.*.*`) trigger `.github/workflows/release.yml`, publishing 5 platform archives, `install.sh`, `install.ps1`, `SHA256SUMS`, and `sbom.spdx.json`.
- **Python & Container Artifacts:** Tag pushes also trigger `.github/workflows/python-wheels.yml` (PyPI wheels with bundled `t81` console script) and `.github/workflows/docker.yml` (smoke-tested container images).

## 3. Signing Policy

Release tags are annotated/signed by the Project Lead (`@t81dev`) or designated Release Managers.

- **Verification:** `git tag -v v4.1.0` (when GPG-signed) and `sha256sum -c SHA256SUMS`.

## 4. Release Process

1.  **Version & Lock Bump:** Update `CMakeLists.txt`, `include/t81/config.hpp` (version constants only), `pyproject.toml`, `sdk/python/t81/__init__.py`, `docs/governance/SUBSTRATE_CONTRACTS.json`, and regenerate `docs/governance/PUBLIC_API_LOCK.json` via `python3 scripts/governance/check_public_api_semver.py --write-lock`.
2.  **Validate:** Run `check_public_api_semver.py`, `check_status_anchor_sync.py`, `test_substrate_contracts.py`, and CI on `main`.
3.  **Notes:** Cut `[X.Y.Z]` in `docs/reference/CHANGELOG.md` and add `docs/releases/vX.Y.Z.md`.
4.  **Tag:** Create annotated tag `vX.Y.Z` on `main` and push it (`git push origin vX.Y.Z`).
5.  **Publish:** Verify the `Release`, `Python Wheels`, and `Docker` workflows succeed and update the GitHub Release notes with the final tag SHA and run links.

## 5. Artifact Retention

- **Production Releases:** Retained indefinitely.
- **Release Candidates:** Retained for at least 1 year.
- **Nightly Builds:** Retained for 30 days.
