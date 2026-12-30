# `cli/model`

Directory documentation for `cli/model`.

## Purpose
- Model weight import and `t81w` emission (`weights.cpp`, `weights_t81w_emitter.cpp`).
- GGUF import and llama.cpp adapters.
- Opt-in ONNX Runtime adapter (`onnx_runtime_adapter.cpp`, `-DT81_ENABLE_ONNX_RUNTIME=ON`).
  The first `onnx-run` slice is a zero-input smoke test with zero-filled inputs.

## Expectations
- Keep behavior deterministic and reproducible.
- Update tests/docs when changing observable behavior.

## See Also
- Root `README.md`
- `../../docs/explanation/ARCHITECTURE.md`
- Relevant docs under `docs/`
