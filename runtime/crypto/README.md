# `runtime/crypto`

Directory documentation for `runtime/crypto`.

## Purpose
This module contains cryptographic primitives used by the T81 runtime.
Currently, it includes:
- **SHA3-512**: A Keccak-based hashing algorithm.

Ed25519 receipt sealing lives in `runtime/src/crypto/ed25519_bundle.cpp`.

## Testing
- Unit tests for SHA3-512 are located in `tests/cpp/test_sha3.cpp`.

## Expectations
- Keep behavior deterministic and reproducible.
- Update tests/docs when changing observable behavior.

## See Also
- Root `README.md`
- `../../docs/explanation/ARCHITECTURE.md`
- Relevant docs under `docs/`
