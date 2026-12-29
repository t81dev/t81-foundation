#!/bin/bash

set -euo pipefail

echo "🧪 Simple AI CLI Test"
echo "====================="

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

# run_ready_ai_probe.sh reads its binaries from build/.
BUILD_DIR="build"

if [[ ! -x "$BUILD_DIR/experiments/ai_tools/t81_ai" ]]; then
  cmake -S . -B "$BUILD_DIR" -DT81_ENABLE_AI_EXPERIMENTS=ON
  cmake --build "$BUILD_DIR" --target t81 t81_ai t81_make_demo_model
fi

OUT_DIR="$BUILD_DIR/ai-cli"
mkdir -p "$OUT_DIR"

"$BUILD_DIR/experiments/ai_tools/t81_ai" --help > "$OUT_DIR/t81_ai_help.log"
grep -q "USAGE:" "$OUT_DIR/t81_ai_help.log"
echo "✅ t81_ai help OK"

MODEL_PATH="$OUT_DIR/ready-demo.t81w" \
  bash examples/ai-and-inference/model-load-canonfs/run_ready_ai_probe.sh \
  > "$OUT_DIR/ready_ai_probe.log" 2>&1 || {
    cat "$OUT_DIR/ready_ai_probe.log"
    echo "❌ ready AI probe failed"
    exit 1
  }
rm -f "$OUT_DIR/ready-demo.t81w"
grep -q '"status": "pass"' "$OUT_DIR/ready_ai_probe.log" || {
  cat "$OUT_DIR/ready_ai_probe.log"
  echo "❌ ready AI probe did not report pass"
  exit 1
}
echo "✅ t81 ai inference run OK"
