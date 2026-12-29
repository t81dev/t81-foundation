"""Pluggable Plane 2 local advisor adapters for DEC-004 Second-Frontier evaluation.

Strict stratification boundary (DEC-004):
- Adapters have **zero** filesystem write authority and never invoke `t81` mutations.
- They return an ``AdvisorOutput`` (or ``None`` to trigger Plane 0 deterministic fallback).
- Any timeout, process error, malformed JSON, or confidence below ``min_confidence``
  returns ``None`` fail-closed so the deterministic fallback executes cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import shlex
import subprocess
import time
from typing import Any, Protocol
from urllib.parse import urlparse
import urllib.request


@dataclass(frozen=True)
class AdvisorOutput:
    proposed_content: str
    confidence: float
    justification: str
    measured_latency_ms: float
    backend_id: str
    evidence_class: str  # "synthetic_modeled" | "local_process_measured" | "local_http_measured"


class LocalAdvisorAdapter(Protocol):
    backend_id: str
    evidence_class: str

    def propose(
        self,
        *,
        task_id: str,
        rel_path: str,
        delta_bytes: int,
        has_unit_test: bool,
        preflight_trit: int,
        proposed_hint: str,
        min_confidence: float,
    ) -> AdvisorOutput | None: ...


class SyntheticD1Scorer:
    """Offline CI-deterministic <1 KB linear scorer (explicitly modeled, not a real LLM)."""

    backend_id = "d1-synthetic-scorer"
    evidence_class = "synthetic_modeled"

    def propose(
        self,
        *,
        task_id: str,
        rel_path: str,
        delta_bytes: int,
        has_unit_test: bool,
        preflight_trit: int,
        proposed_hint: str,
        min_confidence: float,
    ) -> AdvisorOutput | None:
        t0 = time.perf_counter()
        z = 0.45
        if rel_path.startswith(("src/", "tests/", "docs/")):
            z += 0.90
        if rel_path.startswith("config/"):
            z -= 0.40
        if has_unit_test:
            z += 0.85
        if abs(delta_bytes) > 4096:
            z -= 1.60
        conf = 1.0 / (1.0 + math.exp(-z))
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if conf < min_confidence:
            return None
        return AdvisorOutput(
            proposed_content=proposed_hint,
            confidence=conf,
            justification=f"d1 conf={conf:.3f} pf={preflight_trit}",
            measured_latency_ms=elapsed_ms,
            backend_id=self.backend_id,
            evidence_class=self.evidence_class,
        )


class SubprocessLocalModelAdvisor:
    """Invoke an external local CLI model/advisor over stdin/stdout JSON.

    Protocol:
    - Sends one JSON object on stdin:
      ``{"task_id", "rel_path", "delta_bytes", "has_unit_test", "preflight_trit"}``
    - Expects one JSON object on stdout:
      ``{"proposed_content": str, "confidence": float, "justification": str}``
    - Any timeout, non-zero exit, invalid JSON, or confidence < ``min_confidence``
      returns ``None`` fail-closed so Plane 0 deterministic fallback runs.
    """

    evidence_class = "local_process_measured"

    def __init__(
        self,
        command: str | list[str],
        *,
        timeout_sec: float = 15.0,
        backend_id: str = "local-subprocess-advisor",
    ) -> None:
        self.argv = shlex.split(command) if isinstance(command, str) else list(command)
        if not self.argv:
            raise ValueError("command must be non-empty")
        self.timeout_sec = timeout_sec
        self.backend_id = backend_id

    def propose(
        self,
        *,
        task_id: str,
        rel_path: str,
        delta_bytes: int,
        has_unit_test: bool,
        preflight_trit: int,
        proposed_hint: str,
        min_confidence: float,
    ) -> AdvisorOutput | None:
        req = json.dumps(
            {
                "task_id": task_id,
                "rel_path": rel_path,
                "delta_bytes": delta_bytes,
                "has_unit_test": has_unit_test,
                "preflight_trit": preflight_trit,
            },
            sort_keys=True,
        )
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                self.argv,
                input=req,
                capture_output=True,
                text=True,
                timeout=self.timeout_sec,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0:
            return None
        try:
            data = json.loads(proc.stdout.strip())
        except json.JSONDecodeError:
            return None
        if not isinstance(data, dict):
            return None
        content = data.get("proposed_content")
        conf = data.get("confidence")
        just = data.get("justification", "local subprocess advisor")
        if not isinstance(content, str) or not isinstance(conf, (int, float)):
            return None
        conf_f = float(conf)
        if not math.isfinite(conf_f) or conf_f < min_confidence:
            return None
        return AdvisorOutput(
            proposed_content=content,
            confidence=conf_f,
            justification=str(just),
            measured_latency_ms=elapsed_ms,
            backend_id=self.backend_id,
            evidence_class=self.evidence_class,
        )


class OpenAICompatibleLocalAdvisor:
    """Talk to a local OpenAI-compatible server (e.g. llama-server or ollama).

    Fails closed on non-loopback hosts unless ``allow_remote=True`` is set explicitly.
    """

    evidence_class = "local_http_measured"

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:11434/v1/chat/completions",
        model: str = "bitnet-local",
        timeout_sec: float = 20.0,
        allow_remote: bool = False,
    ) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError(f"unsupported URL scheme: {parsed.scheme!r}")
        host = (parsed.hostname or "").lower()
        if not allow_remote and host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError(
                f"refusing non-loopback advisor host {host!r} without allow_remote=True"
            )
        self.base_url = base_url
        self.model = model
        self.timeout_sec = timeout_sec
        self.backend_id = f"local-http:{model}"

    def propose(
        self,
        *,
        task_id: str,
        rel_path: str,
        delta_bytes: int,
        has_unit_test: bool,
        preflight_trit: int,
        proposed_hint: str,
        min_confidence: float,
    ) -> AdvisorOutput | None:
        prompt = (
            "Return strict JSON {\"proposed_content\": str, \"confidence\": float, "
            "\"justification\": str} for task "
            f"{task_id} path={rel_path} delta={delta_bytes} tested={has_unit_test} "
            f"preflight_trit={preflight_trit}."
        )
        payload = json.dumps(
            {
                "model": self.model,
                "temperature": 0.0,
                "messages": [{"role": "user", "content": prompt}],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self.base_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                raw: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        try:
            text = raw["choices"][0]["message"]["content"]
            data = json.loads(text)
            content = data["proposed_content"]
            conf_f = float(data["confidence"])
            just = str(data.get("justification", "local http advisor"))
        except Exception:
            return None
        if not isinstance(content, str) or not math.isfinite(conf_f) or conf_f < min_confidence:
            return None
        return AdvisorOutput(
            proposed_content=content,
            confidence=conf_f,
            justification=just,
            measured_latency_ms=elapsed_ms,
            backend_id=self.backend_id,
            evidence_class=self.evidence_class,
        )
