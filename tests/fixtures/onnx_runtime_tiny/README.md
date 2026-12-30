# Tiny local ONNX fixture

This directory holds a checked-in Identity graph used by the opt-in
`t81 internal onnx-run` zero-input smoke runner. Declared inputs are
zero-filled; caller tensor binding is not implemented.

- Format: ONNX, opset 13, one `float32` input `x` of shape `[1, 2]`
- Lane: governed non-DCP / statistical, default CMake flag
  `T81_ENABLE_ONNX_RUNTIME=OFF`
- `t81 model import` v1 still accepts only `safetensors` / `bitnet` / `gguf`

The fixture is local-only. Default CI does not download Hugging Face graphs
and does not enable ONNX Runtime.
