# Local Hugging Face intake fixture

Tiny checked-in directory used by `t81 model resolve-hf` tests.

- `model.safetensors`: native ternary I8 tensor
- `config.json` / `tokenizer.json`: companion files

These tests stay offline. They do not download from huggingface.co.
