"""Validates TernaryOS output against docs/reference/contracts/ternaryos/*.schema.json."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any


def _repo_root() -> Path:
    override = os.environ.get("T81_REPO_ROOT") or os.environ.get("T81_SOURCE_DIR")
    if override:
        return Path(override).resolve()
    here = Path(__file__).resolve()
    # When bytecode is imported from __pycache__, parents[2] is tests/, not the repo root.
    if here.parent.name == "__pycache__":
        return here.parents[3]
    return here.parents[2]


SCHEMA_DIR = _repo_root() / "docs/reference/contracts/ternaryos"

FILES = {
    "t81.ternaryos-shell.v1": "shell.schema.json",
    "t81.ternaryos-guest.v1": "guest.schema.json",
    "t81.enclave-run.v1": "enclave.schema.json",
    "t81.ternaryos-receipt.v1": "receipt.schema.json",
    "t81.ternaryos-commands.v1": "commands.schema.json",
    "t81.ternaryos-store.v1": "store.schema.json",
    "t81.ternaryos-image.v1": "image.schema.json",
    "t81.ternaryos-verify.v1": "verify.schema.json",
    "t81.ternaryos-error.v1": "error.schema.json",
}

_KNOWN = {"$schema", "$id", "$defs", "$ref", "title", "description", "type", "const", "enum",
          "minimum", "maximum", "minLength", "pattern", "items", "required", "properties",
          "additionalProperties", "oneOf"}
_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int}
_cache: dict[str, dict] = {}


def load(name: str) -> dict:
    if name not in _cache:
        _cache[name] = json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))
    return _cache[name]


def _same(a: Any, b: Any) -> bool:
    return type(a) is type(b) and a == b


def _check(value: Any, schema: dict, path: str) -> None:
    unknown = set(schema) - _KNOWN
    if unknown:
        raise AssertionError(f"{path}: unsupported schema keywords {sorted(unknown)}")
    if "$ref" in schema:
        name, _, pointer = schema["$ref"].partition("#")
        target: Any = load(name)
        for part in filter(None, pointer.split("/")):
            target = target[part]
        _check(value, target, path)
    if "oneOf" in schema:
        errors = []
        for option in schema["oneOf"]:
            try:
                _check(value, option, path)
            except AssertionError as exc:
                errors.append(str(exc))
        matched = len(schema["oneOf"]) - len(errors)
        if matched != 1:
            raise AssertionError(f"{path}: matched {matched} oneOf options: " + " | ".join(errors))
    if "const" in schema and not _same(value, schema["const"]):
        raise AssertionError(f"{path}: expected {schema['const']!r}, got {value!r}")
    if "enum" in schema and not any(_same(value, v) for v in schema["enum"]):
        raise AssertionError(f"{path}: {value!r} not in {schema['enum']}")
    if "type" in schema and type(value) is not _TYPES[schema["type"]]:
        raise AssertionError(f"{path}: expected {schema['type']}, got {type(value).__name__}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            raise AssertionError(f"{path}: string is too short")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            raise AssertionError(f"{path}: {value!r} does not match {schema['pattern']}")
    if type(value) is int:
        if value < schema.get("minimum", value) or value > schema.get("maximum", value):
            raise AssertionError(f"{path}: {value} is out of range")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            _check(item, schema["items"], f"{path}[{i}]")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                raise AssertionError(f"{path}: missing {key!r}")
        if schema.get("additionalProperties") is False and set(value) - set(props):
            raise AssertionError(f"{path}: unexpected {sorted(set(value) - set(props))}")
        for key, sub in props.items():
            if key in value:
                _check(value[key], sub, f"{path}.{key}")


def validate(doc: dict) -> None:
    """Raise AssertionError unless doc matches the schema it names."""
    name = FILES.get(doc.get("schema", ""))
    if name is None:
        raise AssertionError(f"unknown TernaryOS schema {doc.get('schema')!r}")
    _check(doc, load(name), "$")


def receipt_digest(receipt: dict) -> str:
    """Recompute receipt_sha3_512 independently of the CLI."""
    body = json.dumps(receipt["body"], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    data = (receipt["kind"] + "\n" + body).encode("utf-8")
    return "sha3-512:" + hashlib.sha3_512(data).hexdigest()
