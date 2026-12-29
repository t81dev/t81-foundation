#!/usr/bin/env python3
"""Run the ternary substrate conformance corpus against a Python target.

Usage:
    python3 run_kit.py                 # trit-machine model, summary to stdout
    python3 run_kit.py --json out.json # also write a t81.substrate-kit-result.v1 record

Exit status: 0 if every vector matches, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from oracle import CORPUS_JSON, vectors_digest  # noqa: E402
from trit_machine import TritMachine, execute  # noqa: E402

RESULT_SCHEMA = "t81.substrate-kit-result.v1"


def load_corpus(path: Path = CORPUS_JSON) -> dict:
    corpus = json.loads(path.read_text(encoding="utf-8"))
    if vectors_digest(corpus["vectors"]) != corpus["vectors_sha3_512"]:
        raise SystemExit(f"{path}: vectors_sha3_512 does not match vector content")
    return corpus


def run(machine, corpus: dict, executor=execute) -> dict:
    passed, failed = Counter(), Counter()
    failures = []
    for vec in corpus["vectors"]:
        try:
            got = executor(machine, vec)
        except Exception as exc:  # a crash is a conformance failure, not a harness error
            got = {"error": f"{type(exc).__name__}: {exc}"}
        if got == vec["expect"]:
            passed[vec["op"]] += 1
        else:
            failed[vec["op"]] += 1
            if len(failures) < 25:
                failures.append({"id": vec["id"], "expect": vec["expect"], "got": got})
    ops = sorted(set(passed) | set(failed))
    return {
        "schema": RESULT_SCHEMA,
        "target": getattr(machine, "name", type(machine).__name__),
        "corpus_version": corpus["corpus_version"],
        "corpus_vectors_sha3_512": corpus["vectors_sha3_512"],
        "vector_count": corpus["vector_count"],
        "passed": sum(passed.values()),
        "failed": sum(failed.values()),
        "by_op": {op: {"passed": passed[op], "failed": failed[op]} for op in ops},
        "first_failures": failures,
        "claims": "Correctness against the corpus only; no performance or hardware claim.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path, help="write the result record here")
    args = parser.parse_args()
    result = run(TritMachine(), load_corpus())
    if args.json:
        args.json.write_bytes((json.dumps(result, indent=1) + "\n").encode("utf-8"))
    print(f"{result['target']}: {result['passed']}/{result['vector_count']} vectors passed")
    for op, c in result["by_op"].items():
        print(f"  {op:<10} {c['passed']:>5} passed {c['failed']:>4} failed")
    for f in result["first_failures"][:5]:
        print(f"  FAIL {f['id']}: expect {f['expect']} got {f['got']}")
    return 0 if result["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
