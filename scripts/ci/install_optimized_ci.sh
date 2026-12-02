#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PART1="$ROOT/scripts/ci/ci.yml.gz.b64.part1"
PART2="$ROOT/scripts/ci/ci.yml.gz.b64.part2"
OUT="$ROOT/.github/workflows/ci.yml"
python3 - "$PART1" "$PART2" "$OUT" <<'PY'
import base64, gzip, pathlib, sys
p1 = pathlib.Path(sys.argv[1]).read_text().strip()
p2 = pathlib.Path(sys.argv[2]).read_text().strip()
out = pathlib.Path(sys.argv[3])
data = gzip.decompress(base64.b64decode(p1 + p2))
out.write_bytes(data)
print(f"Wrote {out} ({len(data)} bytes)")
PY
