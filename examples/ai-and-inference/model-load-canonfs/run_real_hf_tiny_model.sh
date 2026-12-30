#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$repo_root"

t81_bin="${T81_BIN:-$repo_root/build/t81}"
hf_bin="${HF_BIN:-}"
fixture_dir="$repo_root/tests/fixtures/hf-local-intake"
operator_dir="$repo_root/models/tiny-random-llama"
allow_download="${T81_HF_DOWNLOAD:-0}"

if [[ ! -x "$t81_bin" ]]; then
  echo "error: missing t81 binary at $t81_bin" >&2
  echo "build it first: cmake --build build --target t81" >&2
  exit 1
fi

print_operator_download() {
  cat >&2 <<'EOF'
T81 does not download from huggingface.co. Obtain a local directory first:

  hf download \
    hf-internal-testing/tiny-random-LlamaForCausalLM \
    config.json tokenizer.json model.safetensors \
    --local-dir models/tiny-random-llama

Then rerun this script, or set MODEL_DIR to that directory.
Default CI uses the checked-in offline fixture at tests/fixtures/hf-local-intake
for resolve/import only. That fixture is not a runnable t81_reference_vm model.
EOF
}

resolve_hf_bin() {
  if [[ -n "$hf_bin" && -x "$hf_bin" ]]; then
    printf '%s\n' "$hf_bin"
    return 0
  fi
  if command -v hf >/dev/null 2>&1; then
    command -v hf
    return 0
  fi
  return 1
}

copy_companion_if_present() {
  local src="$1"
  local dest_dir="$2"
  if [[ -f "$src" ]]; then
    cp "$src" "$dest_dir/"
  fi
}

if [[ -n "${MODEL_DIR:-}" ]]; then
  model_dir="$MODEL_DIR"
elif [[ "$allow_download" == "1" ]]; then
  model_dir="$operator_dir"
elif [[ -f "$operator_dir/model.safetensors" || -f "$operator_dir/model.gguf" ]]; then
  model_dir="$operator_dir"
else
  model_dir="$fixture_dir"
fi

if [[ "$allow_download" == "1" ]]; then
  if [[ ! -f "$model_dir/model.safetensors" && ! -f "$model_dir/model.gguf" ]]; then
    mkdir -p "$model_dir"
    if ! resolved_hf="$(resolve_hf_bin)"; then
      echo "error: T81_HF_DOWNLOAD=1 but the Hugging Face CLI 'hf' was not found" >&2
      print_operator_download
      exit 1
    fi
    "$resolved_hf" download \
      hf-internal-testing/tiny-random-LlamaForCausalLM \
      config.json tokenizer.json model.safetensors \
      --local-dir "$model_dir"
  fi
fi

if [[ ! -d "$model_dir" ]]; then
  echo "error: local Hugging Face directory is missing: $model_dir" >&2
  print_operator_download
  exit 1
fi

set +e
resolve_json="$("$t81_bin" model resolve-hf --local-dir "$model_dir" --json)"
resolve_rc=$?
set -e
printf '%s\n' "$resolve_json"
if [[ "$resolve_rc" -ne 0 ]]; then
  echo "error: t81 model resolve-hf failed for $model_dir" >&2
  print_operator_download
  exit "$resolve_rc"
fi

weight_path="$(printf '%s\n' "$resolve_json" | python3 -c 'import json,sys; doc=json.load(sys.stdin);
if not doc.get("ok"):
    raise SystemExit(1)
print(doc["weight"]["path"])')"
weight_format="$(printf '%s\n' "$resolve_json" | python3 -c 'import json,sys; doc=json.load(sys.stdin);
if not doc.get("ok"):
    raise SystemExit(1)
print(doc["weight"]["format"])')"
config_path="$(printf '%s\n' "$resolve_json" | python3 -c 'import json,sys; doc=json.load(sys.stdin);
comp=doc.get("companions",{}).get("config.json",{})
print(comp.get("path") or "")')"
tokenizer_path="$(printf '%s\n' "$resolve_json" | python3 -c 'import json,sys; doc=json.load(sys.stdin);
comp=doc.get("companions",{}).get("tokenizer.json",{})
print(comp.get("path") or "")')"

if [[ "$weight_format" == "onnx" ]]; then
  echo "error: this example imports safetensors or gguf; resolved ONNX is outside model import v1" >&2
  exit 1
fi

tmp_root="$(mktemp -d /tmp/t81-real-hf-flow.XXXXXX)"
import_dir="${IMPORT_DIR:-$tmp_root/imported}"
canon_root="$tmp_root/.t81_canonfs"
program_path="$tmp_root/matmul_real_tensor.t81"
allow_policy="$tmp_root/allow.apl"
deny_policy="$tmp_root/deny.apl"
mkdir -p "$import_dir" "$canon_root"

# resolve-hf next_commands.weights_import writes -o model.t81w in CWD, which
# leaves config.json / tokenizer.json behind in the HF directory. Import into a
# dedicated directory and copy companions beside the imported artifact so later
# inference can still discover them.
copy_companion_if_present "$config_path" "$import_dir"
copy_companion_if_present "$tokenizer_path" "$import_dir"

model_t81w="${MODEL_T81W:-$import_dir/model.t81w}"
model_t81w_dir="$(cd "$(dirname "$model_t81w")" && pwd)"
if [[ "$model_t81w_dir" != "$(cd "$import_dir" && pwd)" ]]; then
  copy_companion_if_present "$config_path" "$model_t81w_dir"
  copy_companion_if_present "$tokenizer_path" "$model_t81w_dir"
fi

import_args=("$weight_path" -o "$model_t81w")
if [[ "$weight_format" == "gguf" ]]; then
  import_args=("$weight_path" --format gguf -o "$model_t81w")
fi
"$t81_bin" weights import "${import_args[@]}" >/tmp/t81_real_hf_import.log
cat /tmp/t81_real_hf_import.log

has_config=false
has_tokenizer=false
[[ -f "$(dirname "$model_t81w")/config.json" ]] && has_config=true
[[ -f "$(dirname "$model_t81w")/tokenizer.json" ]] && has_tokenizer=true

echo "MODEL_DIR=$model_dir"
echo "WEIGHT_PATH=$weight_path"
echo "WEIGHT_FORMAT=$weight_format"
echo "IMPORT_DIR=$import_dir"
echo "IMPORTED_MODEL=$model_t81w"
echo "HAS_CONFIG_JSON=$has_config"
echo "HAS_TOKENIZER_JSON=$has_tokenizer"
echo "INFERENCE_MODEL_FILE=$model_t81w"

tensor_json="$("$t81_bin" model import "$weight_path" --json --hf-local-dir "$model_dir")"
llama_ready="$(printf '%s\n' "$tensor_json" | python3 -c '
import json, sys
doc = json.load(sys.stdin)
names = {t["name"] for t in doc.get("tensors", [])}
needed = {
    "model.layers.0.self_attn.q_proj.weight",
    "model.layers.0.self_attn.k_proj.weight",
}
print("yes" if needed <= names else "no")
')"

if [[ "$llama_ready" != "yes" ]]; then
  echo "SKIP_CANONFS_PROBE=local artifact is importable but is not a runnable llama-dense t81_reference_vm model"
  echo "Later inference should use --model-file $model_t81w or --model-file $weight_path so companions stay discoverable."
  exit 0
fi

tensor_a="model.layers.0.self_attn.q_proj.weight"
tensor_b="model.layers.0.self_attn.k_proj.weight"

model_hash="$("$t81_bin" canonfs put-file "$model_t81w" --canonfs-root "$canon_root")"
model_hash="${model_hash//$'\n'/}"
model_checksum="$("$t81_bin" weights info "$model_t81w" --json | python3 -c 'import sys, json; print(json.load(sys.stdin)["checksum_sha3_512"])')"

cat >"$program_path" <<EOF
fn main() -> i32 {
  let q: i32 = std.tensor.load("$tensor_a");
  let k: i32 = std.tensor.load("$tensor_b");
  let out: Tensor = std.tensor.matmul(q, k);
  let _ = out;
  print(q);
  return 0;
}
EOF

cat >"$allow_policy" <<EOF
(policy
  (tier 1)
  (allowed-ternary-model-hashes ["sha3-512:$model_checksum"])
  (allowed-tensor-hashes ["sha3-512:$model_checksum"]))
EOF

cat >"$deny_policy" <<'EOF'
(policy
  (tier 1)
  (allowed-ternary-model-hashes ["sha3-512:cafebabe"]))
EOF

export T81_CANONFS_ROOT="$canon_root"

echo "TENSOR_A=$tensor_a"
echo "TENSOR_B=$tensor_b"
echo "MODEL_HASH=$model_hash"
echo "MODEL_CHECKSUM=$model_checksum"
echo
echo "[ALLOW]"
"$t81_bin" code run "$program_path" --weights-model "$model_hash" --policy "$allow_policy"
echo
echo "[DENY]"
set +e
"$t81_bin" code run "$program_path" --weights-model "$model_hash" --policy "$deny_policy"
deny_rc=$?
set -e
echo
echo "DENY_EXIT=$deny_rc"
if [[ "$deny_rc" -eq 0 ]]; then
  echo "error: deny policy unexpectedly allowed the model load" >&2
  exit 1
fi
