#!/usr/bin/env python3
"""Tests for the ternary substrate conformance kit.

The mutation tests matter most: a conformance corpus is only useful if it
rejects implementations that are subtly wrong, so each mutant below breaks
one rule from RFC-0049, RFC-0044 or tisc-spec 5.2.1 and must be caught.
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))

import oracle  # noqa: E402
from run_kit import load_corpus, run  # noqa: E402
from trit_machine import TritMachine  # noqa: E402

CORPUS = load_corpus()


def validate(instance, schema, path="$"):
    """Minimal JSON Schema subset used by the RFC-0055 and Commons schemas."""
    errors = []
    types = schema.get("type")
    if types is not None:
        allowed = types if isinstance(types, list) else [types]
        pytypes = {"object": dict, "array": list, "string": str, "integer": int,
                   "boolean": bool, "null": type(None)}
        if not any(isinstance(instance, pytypes[t]) for t in allowed):
            return [f"{path}: expected {allowed}"]
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} not in enum")
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            errors.append(f"{path}: too short")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: does not match {schema['pattern']}")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing {key}")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            errors += [f"{path}: unexpected {k}" for k in instance if k not in props]
        for key, sub in props.items():
            if key in instance:
                errors += validate(instance[key], sub, f"{path}.{key}")
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            errors.append(f"{path}: too few items")
        if schema.get("uniqueItems"):
            seen = [json.dumps(i, sort_keys=True) for i in instance]
            if len(seen) != len(set(seen)):
                errors.append(f"{path}: duplicate items")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors += validate(item, schema["items"], f"{path}[{i}]")
    return errors


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


class CorpusIntegrity(unittest.TestCase):
    def test_committed_corpus_matches_generator(self):
        self.assertEqual((HERE / "corpus.v1.json").read_text(encoding="utf-8"), oracle.render(oracle.build_corpus()),
                         "corpus.v1.json drifted from oracle.py; rerun oracle.py --write")

    def test_header_is_consistent(self):
        self.assertEqual(CORPUS["schema"], "t81.substrate-conformance-corpus.v1")
        self.assertEqual(CORPUS["vector_count"], len(CORPUS["vectors"]))
        self.assertIn("Correctness only", CORPUS["claims"])

    def test_vectors_are_well_formed(self):
        ids = [v["id"] for v in CORPUS["vectors"]]
        self.assertEqual(len(ids), len(set(ids)))
        for v in CORPUS["vectors"]:
            self.assertIn(v["op"], CORPUS["op_sources"], v["id"])
            self.assertEqual(len(v["expect"]), 1, v["id"])
            if "fault" in v["expect"]:
                self.assertIn(v["expect"]["fault"], CORPUS["fault_classes"], v["id"])

    def test_every_operation_and_fault_class_is_exercised(self):
        ops = {v["op"] for v in CORPUS["vectors"]}
        self.assertEqual(ops, set(CORPUS["op_sources"]))
        faults = {v["expect"]["fault"] for v in CORPUS["vectors"] if "fault" in v["expect"]}
        self.assertEqual(faults, set(CORPUS["fault_classes"]))

    def test_covers_the_41_trit_int64_boundary(self):
        widths = {len(v["args"]["a"]) for v in CORPUS["vectors"] if v["op"] == "neg"}
        self.assertTrue({40, 41, 42} <= widths)

    def test_canonical_outputs_have_no_leading_zeros(self):
        for v in CORPUS["vectors"]:
            out = v["expect"].get("value")
            if v["op"] not in ("pack", "unpack") and out is not None:
                self.assertTrue(out == "0" or out[0] != "0", v["id"])


class Independence(unittest.TestCase):
    def test_oracle_and_model_do_not_import_each_other(self):
        self.assertNotIn("trit_machine", imported_modules(HERE / "oracle.py"))
        self.assertNotIn("oracle", imported_modules(HERE / "trit_machine.py"))

    def test_model_never_converts_operands_to_integers(self):
        source = (HERE / "trit_machine.py").read_text(encoding="utf-8")
        for forbidden in ("int(", "from_bt", "to_bt", "divmod(", "% 3", "// 3"):
            self.assertNotIn(forbidden, source, forbidden)


class ModelConformance(unittest.TestCase):
    def test_trit_machine_passes_every_vector(self):
        result = run(TritMachine(), CORPUS)
        self.assertEqual(result["failed"], 0, result["first_failures"][:3])
        self.assertEqual(result["passed"], CORPUS["vector_count"])


def mutant(**overrides):
    cls = type("Mutant", (TritMachine,), {})
    for name, value in overrides.items():
        setattr(cls, name, value)
    return cls()


def _floor_div(self, a, b):
    q, r = TritMachine.div_trunc(self, a, b)
    if self.sign(r) != 0 and self.sign(a) * self.sign(b) < 0:
        q = self.sub(q, [1])
        r = self.add(r, b)
    return q, r


def _unpack_without_tail_check(self, data, count):
    if len(data) != (count + 3) // 4:
        raise ValueError("PACKED_LENGTH")
    out = []
    for i in range(count):
        code = (data[i // 4] >> (2 * (i % 4))) & 0b11
        if code not in self.UNPACK:
            raise ValueError("FORBIDDEN_PATTERN")
        out.append(self.UNPACK[code])
    return out


MUTANTS = {
    "carry dropped when 1+1": dict(FULL_ADDER={**TritMachine.FULL_ADDER, (1, 1, 0): (-1, 0)}),
    "carry sign flipped on -1-1": dict(FULL_ADDER={**TritMachine.FULL_ADDER, (-1, -1, 0): (1, 1)}),
    "product table -1*-1 = -1": dict(PRODUCT={**TritMachine.PRODUCT, (-1, -1): -1}),
    "negation leaves -1 alone": dict(NEGATE={-1: -1, 0: 0, 1: -1}),
    "floor division instead of truncation": dict(div_trunc=_floor_div),
    "overflow check off by one trit": dict(fits=lambda self, t, w: len(self.normalize(t)) <= w + 1),
    "sign read before normalizing": dict(sign=lambda self, a: a[-1]),
    "pack maps -1 to forbidden 0b10": dict(PACK={0: 0b00, 1: 0b01, -1: 0b10}),
    "unpack accepts 0b10 as -1": dict(UNPACK={0b00: 0, 0b01: 1, 0b11: -1, 0b10: -1}),
    "unpack ignores tail bits": dict(unpack=_unpack_without_tail_check),
}


class MutationDetection(unittest.TestCase):
    def test_every_mutant_is_rejected(self):
        survivors = [name for name, overrides in MUTANTS.items()
                     if run(mutant(**overrides), CORPUS)["failed"] == 0]
        self.assertEqual(survivors, [], f"corpus failed to detect: {survivors}")


@unittest.skipUnless(os.environ.get("T81_SUBSTRATE_KIT_RUNNER"), "C++ runner not provided")
class CppRunnerDetection(unittest.TestCase):
    def _run(self, rows):
        with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(rows) + "\n")
        try:
            return subprocess.run([os.environ["T81_SUBSTRATE_KIT_RUNNER"], fh.name],
                                  capture_output=True, text=True, timeout=120)
        finally:
            os.unlink(fh.name)

    def test_runner_rejects_a_corrupted_expectation(self):
        rows = Path(os.environ["T81_SUBSTRATE_KIT_TSV"]).read_text(encoding="utf-8").splitlines()
        for i, row in enumerate(rows[1:], start=1):
            cols = row.split("\t")
            if cols[1] == "mul" and cols[7] == "value" and cols[8] != "0":
                cols[9] += "1"
                rows[i] = "\t".join(cols)
                break
        proc = self._run(rows)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("FAIL", proc.stderr)

    def test_runner_rejects_an_accepted_forbidden_pattern(self):
        rows = Path(os.environ["T81_SUBSTRATE_KIT_TSV"]).read_text(encoding="utf-8").splitlines()
        target = next(r for r in rows if "\tunpack\t" in r and "\tFORBIDDEN_PATTERN\t" in r)
        cols = target.split("\t")
        cols[7], cols[8] = "value", "+"
        proc = self._run([rows[0], "\t".join(cols)])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)


class Records(unittest.TestCase):
    def test_profile_validates_against_rfc0055_schema(self):
        schema = json.loads((ROOT / "spec/rfcs/RFC-0055-hardware-target-profile-schema.json").read_text(encoding="utf-8"))
        profile = json.loads((HERE / "profiles/trit_machine_model.profile.json").read_text(encoding="utf-8"))
        self.assertEqual(validate(profile, schema), [])
        self.assertEqual(profile["experimental_promotion_status"]["current_status"], "Experimental")

    def test_discrepancy_validates_against_commons_schema(self):
        schema = json.loads((ROOT / "docs/research/commons/evidence-discrepancy.schema.json").read_text(encoding="utf-8"))
        for path in sorted((HERE / "discrepancies").glob("*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(validate(record, schema), [], path.name)
            self.assertEqual(record["human_authorization"]["status"], "not_requested")
            for src in record["affected_sources"]:
                self.assertTrue((ROOT / src).exists(), src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
