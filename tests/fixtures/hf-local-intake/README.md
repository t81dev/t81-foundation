# Local Hugging Face intake fixture

Tiny checked-in directory used by `t81 model resolve-hf` tests and by the
offline path of `examples/ai-and-inference/model-load-canonfs/run_real_hf_tiny_model.sh`.

- `model.safetensors`: native ternary I8 tensor
- `config.json` / `tokenizer.json`: companion files

These tests stay offline. They do not download from huggingface.co.
The fixture imports, but it is not a runnable `t81_reference_vm` llama model.
Operator-side download of a real tiny Llama snapshot is documented in the
example README; that step is optional and stays outside default CI.
